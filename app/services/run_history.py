from __future__ import annotations

from app.models.schemas import RunDetail, RunSummary, StatusSummary, TrialMatch
from app.services.db import MatchRunRecord, get_match_run, list_match_runs


def _to_summary(record: MatchRunRecord) -> RunSummary:
    return RunSummary(
        run_id=record.run_id,
        processed_at=record.processed_at,
        input_source=record.input_source,
        total_candidates_evaluated=record.total_candidates_evaluated,
        status_summary=StatusSummary(
            eligible=record.status_eligible,
            ineligible=record.status_ineligible,
            needs_review=record.status_needs_review,
        ),
        audit_record_hash=record.audit_record_hash,
    )


def _parse_matches(raw: list[dict]) -> list[TrialMatch]:
    results: list[TrialMatch] = []
    for item in raw:
        results.append(TrialMatch.model_validate(item))
    return results


def get_run_summaries(*, limit: int = 20, offset: int = 0) -> list[RunSummary]:
    return [_to_summary(record) for record in list_match_runs(limit=limit, offset=offset)]


def get_run_detail(run_id: str) -> RunDetail | None:
    record = get_match_run(run_id)
    if record is None:
        return None
    return RunDetail(
        **_to_summary(record).model_dump(),
        options=record.options_json,
        warnings=record.warnings_json,
        matches=_parse_matches(record.matches_json),
        fhir_extraction_summary=record.fhir_extraction_summary_json,
    )

