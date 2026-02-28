from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from app.models.schemas import MatchOptions, MatchResponse, PatientProfile


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _audit_file() -> Path:
    path = _project_root() / "audit" / "match_runs.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _get_last_record_hash(path: Path) -> str | None:
    if not path.exists():
        return None
    last_hash: str | None = None
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                payload = json.loads(line)
                last_hash = payload.get("record_hash") or last_hash
            except json.JSONDecodeError:
                continue
    return last_hash


def write_audit_record(
    *,
    response: MatchResponse,
    profile: PatientProfile,
    options: MatchOptions,
    input_source: str,
    fhir_extraction_summary: dict[str, Any] | None = None,
) -> tuple[str, str]:
    path = _audit_file()
    prev_hash = _get_last_record_hash(path)
    base_record: dict[str, Any] = {
        "run_id": response.run_id,
        "processed_at": response.processed_at.isoformat(),
        "input_source": input_source,
        "patient_id_hash": profile.patient_id_hash,
        "total_candidates_evaluated": response.total_candidates_evaluated,
        "status_summary": response.status_summary.model_dump(),
        "warnings": response.warnings,
        "top_nct_ids": [match.nct_id for match in response.matches],
        "options": options.model_dump(),
        "prev_hash": prev_hash,
    }
    if fhir_extraction_summary is not None:
        base_record["fhir_extraction_summary"] = fhir_extraction_summary

    canonical = json.dumps(base_record, sort_keys=True, separators=(",", ":"))
    record_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    base_record["record_hash"] = record_hash

    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(base_record, separators=(",", ":")) + "\n")

    return record_hash, str(path)

