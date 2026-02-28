import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.services.clinician_actions import list_clinician_actions


class ClinicianActionsTest(unittest.TestCase):
    def test_list_clinician_actions_filters_by_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            actions_path = Path(tmp_dir) / "clinician_actions.jsonl"
            rows = [
                {
                    "action_id": "a1",
                    "recorded_at": "2026-01-01T00:00:00+00:00",
                    "run_id": "run-1",
                    "nct_id": "NCT_A",
                    "action": "viewed",
                    "notes": None,
                    "metadata": {},
                },
                {
                    "action_id": "a2",
                    "recorded_at": "2026-01-02T00:00:00+00:00",
                    "run_id": "run-2",
                    "nct_id": "NCT_B",
                    "action": "bookmarked",
                    "notes": None,
                    "metadata": {},
                },
            ]
            with actions_path.open("w", encoding="utf-8") as handle:
                for row in rows:
                    handle.write(json.dumps(row) + "\n")

            with patch("app.services.clinician_actions._actions_file", return_value=actions_path):
                filtered = list_clinician_actions(run_id="run-1", limit=20, offset=0)

            self.assertEqual(len(filtered), 1)
            self.assertEqual(filtered[0].action_id, "a1")


if __name__ == "__main__":
    unittest.main()
