from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.models.schemas import ClinicianActionEvent, ClinicianActionRequest, ClinicianActionResponse, ClinicianActionType


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _actions_file() -> Path:
    path = _project_root() / "audit" / "clinician_actions.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def record_clinician_action(request: ClinicianActionRequest) -> ClinicianActionResponse:
    action_id = str(uuid4())
    recorded_at = datetime.now(timezone.utc)

    payload = {
        "action_id": action_id,
        "recorded_at": recorded_at.isoformat(),
        "run_id": request.run_id,
        "nct_id": request.nct_id,
        "action": request.action.value,
        "notes": request.notes,
        "metadata": request.metadata,
    }

    path = _actions_file()
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, separators=(",", ":")) + "\n")

    return ClinicianActionResponse(
        action_id=action_id,
        recorded_at=recorded_at,
        message="Clinician action recorded.",
    )


def list_clinician_actions(*, run_id: str | None = None, limit: int = 50, offset: int = 0) -> list[ClinicianActionEvent]:
    path = _actions_file()
    if not path.exists():
        return []

    items: list[ClinicianActionEvent] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            payload_raw = line.strip()
            if not payload_raw:
                continue
            try:
                payload = json.loads(payload_raw)
                event = ClinicianActionEvent(
                    action_id=str(payload.get("action_id") or ""),
                    recorded_at=datetime.fromisoformat(str(payload.get("recorded_at")).replace("Z", "+00:00")),
                    run_id=str(payload.get("run_id") or ""),
                    nct_id=str(payload.get("nct_id") or ""),
                    action=ClinicianActionType(str(payload.get("action") or "viewed")),
                    notes=payload.get("notes"),
                    metadata=payload.get("metadata") if isinstance(payload.get("metadata"), dict) else {},
                )
            except Exception:
                continue
            if run_id and event.run_id != run_id:
                continue
            items.append(event)

    items.sort(key=lambda item: item.recorded_at, reverse=True)
    return items[offset : offset + limit]
