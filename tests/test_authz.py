import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
from starlette.requests import Request

from app.services.authz import require_roles


class AuthzTest(unittest.TestCase):
    def test_denial_event_written_for_forbidden_role(self) -> None:
        dependency = require_roles({"admin"})
        scope = {"type": "http", "method": "GET", "path": "/v1/feedback", "headers": []}
        request = Request(scope)

        with tempfile.TemporaryDirectory() as tmp_dir:
            denial_path = Path(tmp_dir) / "authz_denials.jsonl"
            with (
                patch("app.services.authz.auth_guards_enabled", return_value=True),
                patch("app.services.authz._denial_log_file", return_value=denial_path),
            ):
                with self.assertRaises(HTTPException):
                    dependency(request=request, x_user_role="read_only", x_api_key=None)

            self.assertTrue(denial_path.exists())
            content = denial_path.read_text(encoding="utf-8")
            self.assertIn("forbidden_role", content)


if __name__ == "__main__":
    unittest.main()
