import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.services.feedback_materialize import apply_retention_policy, materialize_feedback_dataset


class FeedbackMaterializeTest(unittest.TestCase):
    def test_materialize_feedback_dataset_writes_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            audit_dir = root / "audit"
            audit_dir.mkdir(parents=True, exist_ok=True)

            source = audit_dir / "feedback_events.jsonl"
            with source.open("w", encoding="utf-8") as handle:
                handle.write(
                    json.dumps(
                        {
                            "run_id": "run-1",
                            "nct_id": "NCT_A",
                            "feedback": "accepted",
                            "notes": "good",
                            "metadata": {"source": "ui"},
                            "recorded_at": "2026-01-01T00:00:00Z",
                        }
                    )
                    + "\n"
                )
                handle.write("invalid-json\n")

            export_dir = audit_dir / "exports"
            export_dir.mkdir(parents=True, exist_ok=True)

            with (
                patch("app.services.feedback_materialize._feedback_file", return_value=source),
                patch("app.services.feedback_materialize._materialized_dir", return_value=export_dir),
            ):
                result = materialize_feedback_dataset(limit=10)

            self.assertTrue(Path(result.output_path).exists())
            self.assertTrue(Path(result.metadata_path).exists())
            self.assertEqual(result.total_rows, 2)
            self.assertEqual(result.invalid_rows, 1)

    def test_retention_policy_deletes_old_exports(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            export_dir = Path(tmp_dir)
            for idx in range(4):
                data_file = export_dir / f"feedback_dataset_2026010{idx}T000000Z.jsonl"
                meta_file = export_dir / f"feedback_dataset_2026010{idx}T000000Z.meta.json"
                data_file.write_text("{}", encoding="utf-8")
                meta_file.write_text("{}", encoding="utf-8")

            with patch("app.services.feedback_materialize._materialized_dir", return_value=export_dir):
                apply_retention_policy(max_files=2)

            remaining = list(export_dir.glob("feedback_dataset_*.jsonl"))
            self.assertLessEqual(len(remaining), 2)


if __name__ == "__main__":
    unittest.main()
