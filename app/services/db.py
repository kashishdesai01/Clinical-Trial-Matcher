from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from app.models.schemas import MatchOptions, MatchResponse, PatientProfile

try:
    from sqlalchemy import DateTime, Integer, JSON, String, create_engine, select
    from sqlalchemy.exc import SQLAlchemyError
    from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

    SQLALCHEMY_AVAILABLE = True
except ImportError:  # pragma: no cover - exercised only when dependency missing
    SQLALCHEMY_AVAILABLE = False


if SQLALCHEMY_AVAILABLE:
    class Base(DeclarativeBase):
        pass


    class MatchRunRecord(Base):
        __tablename__ = "match_runs"

        id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
        run_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
        processed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
        patient_id_hash: Mapped[str] = mapped_column(String(128), index=True)
        input_source: Mapped[str] = mapped_column(String(32), default="json")
        total_candidates_evaluated: Mapped[int] = mapped_column(Integer, default=0)

        status_eligible: Mapped[int] = mapped_column(Integer, default=0)
        status_ineligible: Mapped[int] = mapped_column(Integer, default=0)
        status_needs_review: Mapped[int] = mapped_column(Integer, default=0)

        options_json: Mapped[dict[str, Any]] = mapped_column(JSON)
        warnings_json: Mapped[list[str]] = mapped_column(JSON)
        matches_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON)
        fhir_extraction_summary_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

        audit_record_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
        created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True),
            default=lambda: datetime.now(timezone.utc),
        )

else:
    @dataclass
    class MatchRunRecord:
        run_id: str = ""
        processed_at: datetime = datetime.now(timezone.utc)
        patient_id_hash: str = ""
        input_source: str = "json"
        total_candidates_evaluated: int = 0
        status_eligible: int = 0
        status_ineligible: int = 0
        status_needs_review: int = 0
        options_json: dict[str, Any] | None = None
        warnings_json: list[str] | None = None
        matches_json: list[dict[str, Any]] | None = None
        fhir_extraction_summary_json: dict[str, Any] | None = None
        audit_record_hash: str | None = None


_ENGINE = None
_SESSION_MAKER = None


def _database_url() -> str | None:
    value = os.getenv("DATABASE_URL")
    if value and value.strip():
        return value.strip()
    return None


def is_configured() -> bool:
    return _database_url() is not None and SQLALCHEMY_AVAILABLE


def _create_engine():
    if not SQLALCHEMY_AVAILABLE:
        return None
    url = _database_url()
    if not url:
        return None
    return create_engine(url, future=True, pool_pre_ping=True)


def _get_engine():
    global _ENGINE
    if _ENGINE is not None:
        return _ENGINE
    _ENGINE = _create_engine()
    return _ENGINE


def _get_session_maker():
    global _SESSION_MAKER
    if _SESSION_MAKER is not None:
        return _SESSION_MAKER
    engine = _get_engine()
    if engine is None:
        return None
    _SESSION_MAKER = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    return _SESSION_MAKER


def init_db() -> bool:
    if not SQLALCHEMY_AVAILABLE:
        return False
    engine = _get_engine()
    if engine is None:
        return False
    Base.metadata.create_all(bind=engine)
    return True


def save_match_run(
    *,
    response: MatchResponse,
    profile: PatientProfile,
    options: MatchOptions,
    input_source: str,
    fhir_extraction_summary: dict[str, Any] | None,
) -> bool:
    if not SQLALCHEMY_AVAILABLE:
        return False

    session_maker = _get_session_maker()
    if session_maker is None:
        return False

    try:
        with session_maker() as session:
            record = MatchRunRecord(
                run_id=response.run_id,
                processed_at=response.processed_at,
                patient_id_hash=profile.patient_id_hash,
                input_source=input_source,
                total_candidates_evaluated=response.total_candidates_evaluated,
                status_eligible=response.status_summary.eligible,
                status_ineligible=response.status_summary.ineligible,
                status_needs_review=response.status_summary.needs_review,
                options_json=options.model_dump(),
                warnings_json=response.warnings,
                matches_json=[item.model_dump() for item in response.matches],
                fhir_extraction_summary_json=fhir_extraction_summary,
                audit_record_hash=response.audit_record_hash,
            )
            session.add(record)
            session.commit()
        return True
    except SQLAlchemyError:
        return False


def list_match_runs(*, limit: int = 20, offset: int = 0) -> list[MatchRunRecord]:
    if not SQLALCHEMY_AVAILABLE:
        return []
    session_maker = _get_session_maker()
    if session_maker is None:
        return []
    with session_maker() as session:
        stmt = (
            select(MatchRunRecord)
            .order_by(MatchRunRecord.processed_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(session.scalars(stmt))


def get_match_run(run_id: str) -> MatchRunRecord | None:
    if not SQLALCHEMY_AVAILABLE:
        return None
    session_maker = _get_session_maker()
    if session_maker is None:
        return None
    with session_maker() as session:
        stmt = select(MatchRunRecord).where(MatchRunRecord.run_id == run_id)
        return session.scalar(stmt)


def reset_db_state_for_tests() -> None:
    global _ENGINE, _SESSION_MAKER
    _ENGINE = None
    _SESSION_MAKER = None

