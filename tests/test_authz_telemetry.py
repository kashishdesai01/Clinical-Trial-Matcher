import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.services.authz_telemetry import summarize_authz_denials


class AuthzTelemetryTest(unittest.TestCase):
    def test_summary_returns_empty_when_log_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            missing_path = Path(tmp_dir) / "authz_denials.jsonl"
            with patch("app.services.authz_telemetry._denial_log_file", return_value=missing_path):
                summary = summarize_authz_denials(limit=10)

        self.assertEqual(summary.total_events, 0)
        self.assertEqual(summary.by_reason, [])
        self.assertEqual(summary.by_path, [])

    def test_summary_aggregates_reason_and_path_counts(self) -> None:
        lines = [
            '{"reason":"forbidden_role","path":"/v1/feedback"}\n',
            '{"reason":"invalid_api_key","path":"/v1/feedback"}\n',
            '{"reason":"forbidden_role","path":"/v1/actions"}\n',
            '{"reason":"forbidden_role","path":"/v1/feedback"}\n',
            'not-json\n',
        ]
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "authz_denials.jsonl"
            path.write_text("".join(lines), encoding="utf-8")
            with patch("app.services.authz_telemetry._denial_log_file", return_value=path):
                summary = summarize_authz_denials(limit=5)

        self.assertEqual(summary.total_events, 4)
        self.assertEqual(summary.by_reason[0].key, "forbidden_role")
        self.assertEqual(summary.by_reason[0].count, 3)
        self.assertEqual(summary.by_path[0].key, "/v1/feedback")
        self.assertEqual(summary.by_path[0].count, 3)


if __name__ == "__main__":
    unittest.main()
