from __future__ import annotations

from dataclasses import dataclass
import os
from typing import Any

import httpx


@dataclass
class OntologyHit:
    code: str
    label: str
    source: str
    confidence: float
    source_url: str | None = None
    source_id: str | None = None


def external_lookup_enabled() -> bool:
    raw = os.getenv("ONTOLOGY_EXTERNAL_ENABLED", "false").strip().lower()
    return raw in {"1", "true", "yes", "on"}


def _timeout_seconds() -> float:
    raw = os.getenv("ONTOLOGY_EXTERNAL_TIMEOUT_SECONDS", "2.5").strip()
    try:
        value = float(raw)
        return max(0.5, value)
    except ValueError:
        return 2.5


def _first_list_item(value: Any) -> Any | None:
    if isinstance(value, list) and value:
        return value[0]
    return None


def map_snomed(text: str) -> OntologyHit | None:
    query = text.strip()
    if not query:
        return None

    endpoint = "https://clinicaltables.nlm.nih.gov/api/snomedct/v3/search"
    params = {"terms": query, "maxList": 1}

    try:
        with httpx.Client(timeout=_timeout_seconds()) as client:
            response = client.get(endpoint, params=params)
            response.raise_for_status()
            payload = response.json()
    except Exception:
        return None

    if not isinstance(payload, list) or len(payload) < 2:
        return None

    codes = payload[1] if isinstance(payload[1], list) else []
    code = _first_list_item(codes)
    if code is None:
        return None

    # Display labels are typically in payload[3] when present.
    label = None
    if len(payload) > 3 and isinstance(payload[3], list):
        candidate = _first_list_item(payload[3])
        if isinstance(candidate, list):
            label = str(_first_list_item(candidate) or code)
        elif isinstance(candidate, str):
            label = candidate

    return OntologyHit(
        code=str(code),
        label=label or query,
        source="NLM ClinicalTables SNOMEDCT",
        confidence=0.74,
        source_url="https://clinicaltables.nlm.nih.gov/apidoc/snomedct/v3/doc.html",
        source_id=str(code),
    )


def map_mesh(text: str) -> OntologyHit | None:
    query = text.strip()
    if not query:
        return None

    endpoint = "https://id.nlm.nih.gov/mesh/lookup/descriptor"
    params = {"label": query, "match": "contains", "limit": 1}

    try:
        with httpx.Client(timeout=_timeout_seconds()) as client:
            response = client.get(endpoint, params=params)
            response.raise_for_status()
            payload = response.json()
    except Exception:
        return None

    if not isinstance(payload, list) or not payload:
        return None

    first = payload[0] if isinstance(payload[0], dict) else None
    if first is None:
        return None

    label = str(first.get("label") or query)
    resource = str(first.get("resource") or "")
    code = resource.rsplit("/", 1)[-1] if "/" in resource else resource
    if not code:
        return None

    return OntologyHit(
        code=code,
        label=label,
        source="NLM MeSH API",
        confidence=0.71,
        source_url="https://id.nlm.nih.gov/mesh/",
        source_id=code,
    )
