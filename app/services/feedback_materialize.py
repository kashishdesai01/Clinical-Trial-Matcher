from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.models.schemas import FeedbackMaterializeResponse, FeedbackSignal


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _feedback_file() -> Path:
    return _project_root() / "audit" / "feedback_events.jsonl"


def _materialized_dir() -> Path:
    path = _project_root() / "audit" / "exports"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _retention_max_files() -> int:
    raw = os.getenv("FEEDBACK_DATASET_RETENTION_MAX_FILES", "50").strip()
    try:
        value = int(raw)
        return max(1, value)
    except ValueError:
        return 50


def apply_retention_policy(*, max_files: int | None = None) -> None:
    target_max = _retention_max_files() if max_files is None else max(1, int(max_files))
    directory = _materialized_dir()
    files = sorted(directory.glob("feedback_dataset_*.jsonl"), key=lambda item: item.stat().st_mtime, reverse=True)
    if len(files) <= target_max:
        return

    for dataset_path in files[target_max:]:
        meta_path = dataset_path.with_suffix(".meta.json")
        try:
            dataset_path.unlink(missing_ok=True)
        except Exception:
            pass
        try:
            meta_path.unlink(missing_ok=True)
        except Exception:
            pass


def materialize_feedback_dataset(*, limit: int = 5000) -> FeedbackMaterializeResponse:
    source = _feedback_file()
    dataset_id = str(uuid4())
    generated_at = datetime.now(timezone.utc)
    stamp = generated_at.strftime("%Y%m%dT%H%M%SZ")

    output_path = _materialized_dir() / f"feedback_dataset_{stamp}.jsonl"
    metadata_path = _materialized_dir() / f"feedback_dataset_{stamp}.meta.json"

    total_rows = 0
    invalid_rows = 0

    with output_path.open("w", encoding="utf-8") as out:
        if source.exists():
            with source.open("r", encoding="utf-8") as handle:
                for line in handle:
                    if total_rows >= limit:
                        break
                    payload_raw = line.strip()
                    if not payload_raw:
                        continue
                    total_rows += 1

                    try:
                        payload = json.loads(payload_raw)
                        run_id = str(payload.get("run_id") or "").strip()
                        nct_id = str(payload.get("nct_id") or "").strip()
                        feedback = FeedbackSignal(str(payload.get("feedback") or "").strip()).value
                        if not run_id or not nct_id:
                            raise ValueError("missing required key")
                    except Exception:
                        invalid_rows += 1
                        continue

                    # Training-safe normalized feedback row.
                    normalized = {
                        "dataset_id": dataset_id,
                        "run_id": run_id,
                        "nct_id": nct_id,
                        "feedback": feedback,
                        "notes": payload.get("notes"),
                        "metadata": payload.get("metadata") or {},
                        "recorded_at": payload.get("recorded_at"),
                    }
                    out.write(json.dumps(normalized, separators=(",", ":")) + "\n")

    meta = {
        "dataset_id": dataset_id,
        "generated_at": generated_at.isoformat(),
        "source_path": str(source),
        "output_path": str(output_path),
        "total_rows": total_rows,
        "invalid_rows": invalid_rows,
        "schema_version": "feedback-dataset-v1",
    }
    with metadata_path.open("w", encoding="utf-8") as meta_file:
        json.dump(meta, meta_file, separators=(",", ":"))

    apply_retention_policy()

    return FeedbackMaterializeResponse(
        dataset_id=dataset_id,
        generated_at=generated_at,
        output_path=str(output_path),
        metadata_path=str(metadata_path),
        total_rows=total_rows,
        invalid_rows=invalid_rows,
    )
