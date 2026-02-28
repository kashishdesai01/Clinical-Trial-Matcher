from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from app.models.schemas import AuthzDenialSummaryItem, AuthzDenialSummaryResponse


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _denial_log_file() -> Path:
    return _project_root() / "audit" / "authz_denials.jsonl"


def summarize_authz_denials(*, limit: int = 20) -> AuthzDenialSummaryResponse:
    path = _denial_log_file()
    if not path.exists():
        return AuthzDenialSummaryResponse(generated_at=datetime.now(timezone.utc))

    reason_counts: Counter[str] = Counter()
    path_counts: Counter[str] = Counter()
    total = 0

    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            payload_raw = line.strip()
            if not payload_raw:
                continue
            try:
                payload = json.loads(payload_raw)
            except json.JSONDecodeError:
                continue

            total += 1
            reason = str(payload.get("reason") or "unknown")
            endpoint = str(payload.get("path") or "unknown")
            reason_counts[reason] += 1
            path_counts[endpoint] += 1

    by_reason = [AuthzDenialSummaryItem(key=key, count=count) for key, count in reason_counts.most_common(limit)]
    by_path = [AuthzDenialSummaryItem(key=key, count=count) for key, count in path_counts.most_common(limit)]

    return AuthzDenialSummaryResponse(
        generated_at=datetime.now(timezone.utc),
        total_events=total,
        by_reason=by_reason,
        by_path=by_path,
    )
