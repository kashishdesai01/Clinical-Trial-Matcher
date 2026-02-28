import asyncio
import unittest
from unittest.mock import patch

from app.services import feedback_scheduler


class FeedbackSchedulerTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        await feedback_scheduler.stop_feedback_scheduler()

    async def asyncTearDown(self) -> None:
        await feedback_scheduler.stop_feedback_scheduler()

    async def test_scheduler_starts_and_stops_when_enabled(self) -> None:
        async def noop_loop():
            await asyncio.sleep(0)

        with (
            patch("app.services.feedback_scheduler._enabled", return_value=True),
            patch("app.services.feedback_scheduler._scheduler_loop", new=noop_loop),
        ):
            feedback_scheduler.start_feedback_scheduler()
            await asyncio.sleep(0)
            await feedback_scheduler.stop_feedback_scheduler()

        self.assertIsNone(feedback_scheduler._SCHEDULER_TASK)


if __name__ == "__main__":
    unittest.main()
