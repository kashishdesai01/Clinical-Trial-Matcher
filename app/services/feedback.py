from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.models.schemas import FeedbackRequest, FeedbackResponse


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _feedback_file() -> Path:
    path = _project_root() / "audit" / "feedback_events.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def record_feedback(request: FeedbackRequest) -> FeedbackResponse:
    feedback_id = str(uuid4())
    recorded_at = datetime.now(timezone.utc)

    payload = {
      "feedback_id": feedback_id,
      "recorded_at": recorded_at.isoformat(),
      "run_id": request.run_id,
      "nct_id": request.nct_id,
      "feedback": request.feedback.value,
      "notes": request.notes,
      "metadata": request.metadata,
    }

    path = _feedback_file()
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, separators=(",", ":")) + "\n")

    return FeedbackResponse(
        feedback_id=feedback_id,
        recorded_at=recorded_at,
        message="Feedback recorded.",
    )
