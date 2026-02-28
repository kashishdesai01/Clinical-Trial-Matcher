from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

import httpx

from app.data.sample_trials import SAMPLE_TRIALS
from app.models.schemas import (
    EligibilityStatus,
    MatchOptions,
    MatchResponse,
    PatientProfile,
    StatusSummary,
    TrialMatch,
)
from app.services.audit import write_audit_record
from app.services.clinicaltrials import fetch_trials
from app.services.db import is_configured as db_is_configured
from app.services.db import save_match_run
from app.services.eligibility import evaluate_trial
from app.services.ontology import normalize_patient_profile


def _status_priority(status: EligibilityStatus) -> int:
    if status == EligibilityStatus.ELIGIBLE:
        return 0
    if status == EligibilityStatus.NEEDS_REVIEW:
        return 1
    return 2


def _summary(matches: list[TrialMatch]) -> StatusSummary:
    summary = StatusSummary()
    for match in matches:
        if match.eligibility_status == EligibilityStatus.ELIGIBLE:
            summary.eligible += 1
        elif match.eligibility_status == EligibilityStatus.NEEDS_REVIEW:
            summary.needs_review += 1
        else:
            summary.ineligible += 1
    return summary


async def run_match(
    profile: PatientProfile,
    options: MatchOptions,
    *,
    input_source: str = "json",
    fhir_extraction_summary: dict | None = None,
) -> MatchResponse:
    warnings: list[str] = []
    normalisation_warnings: list[str] = []
    raw_trials: list[dict] = []
    normalization = normalize_patient_profile(profile)
    normalized_profile = normalization.profile
    normalisation_warnings.extend(normalization.warnings)

    try:
        raw_trials, fetch_warnings = await fetch_trials(profile=normalized_profile, options=options)
        warnings.extend(fetch_warnings)
    except (httpx.HTTPError, httpx.TimeoutException) as exc:
        warnings.append(f"Live ClinicalTrials.gov retrieval failed: {exc.__class__.__name__}.")
        if options.use_sample_data_on_failure:
            raw_trials = SAMPLE_TRIALS.copy()
            warnings.append("Using local sample trial dataset fallback.")
        else:
            raw_trials = []

    evaluated = [evaluate_trial(normalized_profile, trial) for trial in raw_trials]
    if not options.include_conflicts:
        evaluated = [item for item in evaluated if item.eligibility_status != EligibilityStatus.INELIGIBLE]

    evaluated = [item for item in evaluated if item.match_score >= options.min_score]
    evaluated.sort(key=lambda m: (_status_priority(m.eligibility_status), -m.match_score))
    final_matches = evaluated[: options.max_results]

    response = MatchResponse(
        run_id=str(uuid4()),
        processed_at=datetime.now(tz=timezone.utc),
        total_candidates_evaluated=len(raw_trials),
        status_summary=_summary(final_matches),
        normalisation_summary=normalization.summary,
        normalisation_warnings=normalisation_warnings,
        warnings=warnings,
        matches=final_matches,
    )
    record_hash, audit_log_path = write_audit_record(
        response=response,
        profile=normalized_profile,
        options=options,
        input_source=input_source,
        fhir_extraction_summary=fhir_extraction_summary,
    )
    response.audit_record_hash = record_hash
    response.audit_log_path = audit_log_path
    saved = save_match_run(
        response=response,
        profile=normalized_profile,
        options=options,
        input_source=input_source,
        fhir_extraction_summary=fhir_extraction_summary,
    )
    if db_is_configured() and not saved:
        response.warnings.append("Failed to persist match run to database.")
    return response
