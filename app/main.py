import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.services.feedback_scheduler import start_feedback_scheduler, stop_feedback_scheduler


app = FastAPI(
    title="Clinical Trial Matcher API",
    version="0.1.0",
    description="Safety-first NSCLC clinical trial matcher MVP",
)

app.include_router(router)

logger = logging.getLogger(__name__)


def _error_response(
    *,
    status_code: int,
    code: str,
    message: str,
    details: object | None = None,
) -> JSONResponse:
    payload: dict[str, object] = {
        "error": {
            "code": code,
            "message": message,
        }
    }
    if details is not None:
        payload["error"]["details"] = details
    return JSONResponse(status_code=status_code, content=payload)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    del request
    return _error_response(
        status_code=422,
        code="validation_error",
        message="Request validation failed.",
        details=exc.errors(),
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    del request
    detail = exc.detail
    if isinstance(detail, dict):
        code = str(detail.get("code") or "http_error")
        message = str(detail.get("message") or "HTTP error.")
        details = detail.get("details")
        return _error_response(status_code=exc.status_code, code=code, message=message, details=details)

    return _error_response(
        status_code=exc.status_code,
        code="http_error",
        message=str(detail) if detail else "HTTP error.",
    )


@app.on_event("startup")
def startup_event() -> None:
    start_feedback_scheduler()
    logger.info("App startup complete. Use Alembic migrations to manage database schema.")


@app.on_event("shutdown")
async def shutdown_event() -> None:
    await stop_feedback_scheduler()
