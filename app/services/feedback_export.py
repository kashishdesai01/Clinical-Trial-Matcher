from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from app.models.schemas import FeedbackExportItem, FeedbackExportResponse, FeedbackSignal


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _feedback_file() -> Path:
    return _project_root() / "audit" / "feedback_events.jsonl"


def export_feedback_summary(*, limit: int = 100) -> FeedbackExportResponse:
    path = _feedback_file()
    if not path.exists():
        return FeedbackExportResponse(
            generated_at=datetime.now(timezone.utc),
            total_events=0,
            invalid_events=0,
            items=[],
        )

    total_events = 0
    invalid_events = 0
    aggregated: dict[str, dict[str, int]] = defaultdict(lambda: {"accepted": 0, "rejected": 0, "referred": 0, "total": 0})

    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            payload_raw = line.strip()
            if not payload_raw:
                continue
            total_events += 1

            try:
                payload = json.loads(payload_raw)
                nct_id = str(payload.get("nct_id") or "").strip()
                signal_raw = str(payload.get("feedback") or "").strip()
                signal = FeedbackSignal(signal_raw)
                if not nct_id:
                    raise ValueError("missing nct_id")
            except Exception:
                invalid_events += 1
                continue

            item = aggregated[nct_id]
            item[signal.value] += 1
            item["total"] += 1

    rows: list[FeedbackExportItem] = []
    for nct_id, counts in aggregated.items():
        total = counts["total"]
        accepted = counts["accepted"]
        acceptance_rate = round(accepted / total, 3) if total else 0.0
        rows.append(
            FeedbackExportItem(
                nct_id=nct_id,
                total_events=total,
                accepted=accepted,
                rejected=counts["rejected"],
                referred=counts["referred"],
                acceptance_rate=acceptance_rate,
            )
        )

    rows.sort(key=lambda row: (row.total_events, row.acceptance_rate), reverse=True)

    return FeedbackExportResponse(
        generated_at=datetime.now(timezone.utc),
        total_events=total_events,
        invalid_events=invalid_events,
        items=rows[:limit],
    )
