from __future__ import annotations

import asyncio
import logging
import os

from app.services.feedback_materialize import materialize_feedback_dataset


logger = logging.getLogger(__name__)

_SCHEDULER_TASK: asyncio.Task | None = None


def _enabled() -> bool:
    raw = os.getenv("FEEDBACK_MATERIALIZE_AUTOMATION", "false").strip().lower()
    return raw in {"1", "true", "yes", "on"}


def _interval_seconds() -> int:
    raw = os.getenv("FEEDBACK_MATERIALIZE_INTERVAL_SECONDS", "21600").strip()
    try:
        value = int(raw)
        return max(60, value)
    except ValueError:
        return 21600


def _limit_rows() -> int:
    raw = os.getenv("FEEDBACK_MATERIALIZE_LIMIT_ROWS", "5000").strip()
    try:
        return max(1, int(raw))
    except ValueError:
        return 5000


async def _scheduler_loop() -> None:
    interval = _interval_seconds()
    limit = _limit_rows()
    logger.info("Feedback materialization scheduler started interval=%s limit=%s", interval, limit)

    while True:
        try:
            materialize_feedback_dataset(limit=limit)
        except Exception:
            logger.exception("Feedback materialization scheduler iteration failed")
        await asyncio.sleep(interval)


def start_feedback_scheduler() -> None:
    global _SCHEDULER_TASK
    if not _enabled():
        return
    if _SCHEDULER_TASK is not None and not _SCHEDULER_TASK.done():
        return

    loop = asyncio.get_running_loop()
    _SCHEDULER_TASK = loop.create_task(_scheduler_loop(), name="feedback-materialize-scheduler")


async def stop_feedback_scheduler() -> None:
    global _SCHEDULER_TASK
    if _SCHEDULER_TASK is None:
        return
    _SCHEDULER_TASK.cancel()
    try:
        await _SCHEDULER_TASK
    except asyncio.CancelledError:
        pass
    _SCHEDULER_TASK = None
