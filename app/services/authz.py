from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from collections.abc import Callable

from fastapi import Header, HTTPException, Request


def auth_guards_enabled() -> bool:
    raw = os.getenv("AUTH_GUARDS_ENABLED", "false").strip().lower()
    return raw in {"1", "true", "yes", "on"}


def _configured_api_key() -> str | None:
    value = os.getenv("API_ACCESS_KEY")
    if value and value.strip():
        return value.strip()
    return None


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _denial_log_file() -> Path:
    path = _project_root() / "audit" / "authz_denials.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _write_denial_event(*, path: str, reason: str, role: str | None) -> None:
    payload = {
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "path": path,
        "reason": reason,
        "role": role,
    }
    target = _denial_log_file()
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, separators=(",", ":")) + "\n")


def require_roles(allowed_roles: set[str]) -> Callable[..., str]:
    normalized_allowed = {role.strip().lower() for role in allowed_roles}

    def dependency(
        request: Request,
        x_user_role: str | None = Header(default=None),
        x_api_key: str | None = Header(default=None),
    ) -> str:
        if not auth_guards_enabled():
            return "guard_disabled"

        configured_key = _configured_api_key()
        if configured_key is not None and x_api_key != configured_key:
            _write_denial_event(path=str(request.url.path), reason="invalid_api_key", role=x_user_role)
            raise HTTPException(
                status_code=401,
                detail={
                    "code": "unauthorized",
                    "message": "Invalid API access key.",
                },
            )

        role = (x_user_role or "").strip().lower()
        if role not in normalized_allowed:
            _write_denial_event(path=str(request.url.path), reason="forbidden_role", role=role or None)
            raise HTTPException(
                status_code=403,
                detail={
                    "code": "forbidden",
                    "message": "Role not permitted for this operation.",
                },
            )

        return role

    return dependency
