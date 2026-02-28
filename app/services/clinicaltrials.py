from __future__ import annotations

import asyncio
import logging
import os
import time
from typing import Any

import httpx

from app.data.sample_trials import SAMPLE_TRIALS
from app.models.schemas import MatchOptions, PatientProfile
from app.services.trial_cache import build_cache_key, get_json, set_json


API_BASE_URL = "https://clinicaltrials.gov/api/v2"
logger = logging.getLogger(__name__)

_MAX_RETRIES = int(os.getenv("CTGOV_MAX_RETRIES", "3"))
_RETRY_BACKOFF_SECONDS = (1.0, 2.0, 4.0)
_MAX_REQUESTS_PER_SECOND = float(os.getenv("CTGOV_MAX_RPS", "10"))
_MIN_REQUEST_INTERVAL = 1.0 / max(1.0, _MAX_REQUESTS_PER_SECOND)
_CIRCUIT_FAILURE_THRESHOLD = int(os.getenv("CTGOV_CIRCUIT_FAILURE_THRESHOLD", "5"))
_CIRCUIT_OPEN_SECONDS = float(os.getenv("CTGOV_CIRCUIT_OPEN_SECONDS", "30"))
_MAX_FETCH_PAGES = 3

_LAST_REQUEST_AT = 0.0
_RATE_LIMIT_LOCK = asyncio.Lock()
_STATE_LOCK = asyncio.Lock()
_CONSECUTIVE_FAILURES = 0
_CIRCUIT_OPEN_UNTIL = 0.0


def _nsclc_query_terms(profile: PatientProfile) -> str:
    diagnosis_text = " ".join(d.text.lower() for d in profile.diagnoses)
    if "non-small cell" in diagnosis_text or "nsclc" in diagnosis_text:
        return "non-small cell lung cancer OR NSCLC"
    return "non-small cell lung cancer OR NSCLC"


def _normalize_trial_phase(raw_study: dict[str, Any]) -> str:
    phases = (
        raw_study.get("protocolSection", {})
        .get("designModule", {})
        .get("phases", [])
    )
    if not phases:
        return "UNKNOWN"
    return ",".join(phases)


def _extract_studies(payload: dict[str, Any]) -> list[dict[str, Any]]:
    studies = payload.get("studies")
    if isinstance(studies, list):
        return studies
    return []


async def _respect_rate_limit() -> None:
    global _LAST_REQUEST_AT
    async with _RATE_LIMIT_LOCK:
        now = time.monotonic()
        elapsed = now - _LAST_REQUEST_AT
        wait_seconds = _MIN_REQUEST_INTERVAL - elapsed
        if wait_seconds > 0:
            await asyncio.sleep(wait_seconds)
        _LAST_REQUEST_AT = time.monotonic()


async def _is_circuit_open() -> bool:
    async with _STATE_LOCK:
        now = time.monotonic()
        return _CIRCUIT_OPEN_UNTIL > now


async def _register_failure() -> None:
    global _CONSECUTIVE_FAILURES, _CIRCUIT_OPEN_UNTIL
    async with _STATE_LOCK:
        _CONSECUTIVE_FAILURES += 1
        if _CONSECUTIVE_FAILURES >= _CIRCUIT_FAILURE_THRESHOLD:
            _CIRCUIT_OPEN_UNTIL = time.monotonic() + _CIRCUIT_OPEN_SECONDS


async def _register_success() -> None:
    global _CONSECUTIVE_FAILURES, _CIRCUIT_OPEN_UNTIL
    async with _STATE_LOCK:
        _CONSECUTIVE_FAILURES = 0
        _CIRCUIT_OPEN_UNTIL = 0.0


def _find_sample_trial(nct_id: str) -> dict[str, Any] | None:
    target = nct_id.strip().upper()
    for study in SAMPLE_TRIALS:
        ident = study.get("protocolSection", {}).get("identificationModule", {})
        candidate = str(ident.get("nctId") or "").upper()
        if candidate == target:
            study["normalized_phase"] = _normalize_trial_phase(study)
            return study
    return None


def _can_retry(error: Exception) -> bool:
    if isinstance(error, httpx.HTTPStatusError):
        status_code = error.response.status_code
        # Retry 429 and 5xx; do not retry most client-side request errors.
        return status_code == 429 or status_code >= 500
    return True


async def _request_json(
    *,
    client: httpx.AsyncClient,
    endpoint: str,
    params: dict[str, Any],
) -> dict[str, Any]:
    if await _is_circuit_open():
        raise httpx.RequestError("ClinicalTrials.gov client circuit breaker is open.")

    attempt = 0
    while True:
        await _respect_rate_limit()
        start = time.perf_counter()
        try:
            response = await client.get(endpoint, params=params)
            response.raise_for_status()
            payload = response.json()
            await _register_success()
            latency_ms = (time.perf_counter() - start) * 1000
            logger.info("ClinicalTrials request success attempt=%s latency_ms=%.2f", attempt + 1, latency_ms)
            return payload
        except Exception as exc:
            retryable = _can_retry(exc)
            if retryable:
                await _register_failure()
            if not retryable or attempt >= _MAX_RETRIES:
                logger.warning("ClinicalTrials request failed attempt=%s retryable=%s", attempt + 1, retryable)
                raise

            delay = _RETRY_BACKOFF_SECONDS[min(attempt, len(_RETRY_BACKOFF_SECONDS) - 1)]
            logger.warning("ClinicalTrials request retrying attempt=%s delay=%.1f", attempt + 2, delay)
            await asyncio.sleep(delay)
            attempt += 1


async def fetch_trials(profile: PatientProfile, options: MatchOptions) -> tuple[list[dict[str, Any]], list[str]]:
    query = _nsclc_query_terms(profile)
    warnings: list[str] = []
    trials: list[dict[str, Any]] = []
    next_page_token: str | None = None

    params = {
        "query.cond": query,
        "pageSize": min(100, max(10, options.max_results * 2)),
        "format": "json",
    }
    if options.statuses:
        params["filter.overallStatus"] = ",".join(options.statuses)

    cache_key = build_cache_key(
        "ctgov:studies",
        {
            "query": query,
            "statuses": options.statuses,
            "max_results": options.max_results,
            "phases": options.phases,
        },
    )
    cached_trials = await get_json(cache_key)
    if isinstance(cached_trials, list):
        return cached_trials, warnings

    async with httpx.AsyncClient(timeout=12.0) as client:
        for _ in range(_MAX_FETCH_PAGES):
            if len(trials) >= max(30, options.max_results * 3):
                break
            if next_page_token:
                params["pageToken"] = next_page_token

            payload = await _request_json(
                client=client,
                endpoint=f"{API_BASE_URL}/studies",
                params=params,
            )
            chunk = _extract_studies(payload)
            trials.extend(chunk)
            next_page_token = payload.get("nextPageToken")
            if not next_page_token:
                break

    if not trials:
        warnings.append("No trials returned from ClinicalTrials.gov for current filters.")

    for study in trials:
        study["normalized_phase"] = _normalize_trial_phase(study)

    if options.phases:
        allowed = {phase.upper() for phase in options.phases}
        filtered_trials: list[dict[str, Any]] = []
        for study in trials:
            normalized = str(study.get("normalized_phase", "")).upper()
            phase_tokens = {token.strip() for token in normalized.split(",") if token.strip()}
            if phase_tokens & allowed:
                filtered_trials.append(study)
        trials = filtered_trials

    await set_json(cache_key, trials)
    return trials, warnings


async def fetch_trial_detail(nct_id: str) -> dict[str, Any] | None:
    cache_key = build_cache_key("ctgov:trial_detail", {"nct_id": nct_id.upper()})
    cached_trial = await get_json(cache_key)
    if isinstance(cached_trial, dict):
        return cached_trial

    params = {
        "query.id": nct_id,
        "pageSize": 1,
        "format": "json",
    }

    async with httpx.AsyncClient(timeout=12.0) as client:
        payload = await _request_json(
            client=client,
            endpoint=f"{API_BASE_URL}/studies",
            params=params,
        )

    studies = _extract_studies(payload)
    if studies:
        study = studies[0]
        study["normalized_phase"] = _normalize_trial_phase(study)
        await set_json(cache_key, study)
        return study

    fallback = _find_sample_trial(nct_id)
    if fallback is not None:
        await set_json(cache_key, fallback)
    return fallback


def reset_client_state_for_tests() -> None:
    global _LAST_REQUEST_AT, _CONSECUTIVE_FAILURES, _CIRCUIT_OPEN_UNTIL
    _LAST_REQUEST_AT = 0.0
    _CONSECUTIVE_FAILURES = 0
    _CIRCUIT_OPEN_UNTIL = 0.0
