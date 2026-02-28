import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.services.feedback_export import export_feedback_summary


class FeedbackExportTest(unittest.TestCase):
    def test_export_feedback_summary_aggregates_signals(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            feedback_path = Path(tmp_dir) / "feedback_events.jsonl"
            rows = [
                {"nct_id": "NCT_A", "feedback": "accepted"},
                {"nct_id": "NCT_A", "feedback": "rejected"},
                {"nct_id": "NCT_B", "feedback": "accepted"},
                {"nct_id": "NCT_B", "feedback": "accepted"},
                {"nct_id": "", "feedback": "accepted"},
                "not-json",
            ]
            with feedback_path.open("w", encoding="utf-8") as handle:
                for row in rows:
                    if isinstance(row, str):
                        handle.write(row + "\n")
                    else:
                        handle.write(json.dumps(row) + "\n")

            with patch("app.services.feedback_export._feedback_file", return_value=feedback_path):
                result = export_feedback_summary(limit=10)

            self.assertEqual(result.total_events, 6)
            self.assertEqual(result.invalid_events, 2)
            self.assertEqual(len(result.items), 2)
            self.assertEqual(result.items[0].nct_id, "NCT_B")
            self.assertEqual(result.items[0].accepted, 2)

    def test_export_feedback_summary_empty_when_file_missing(self) -> None:
        with patch("app.services.feedback_export._feedback_file", return_value=Path("/tmp/does-not-exist-feedback.jsonl")):
            result = export_feedback_summary(limit=10)
        self.assertEqual(result.total_events, 0)
        self.assertEqual(result.items, [])


if __name__ == "__main__":
    unittest.main()
