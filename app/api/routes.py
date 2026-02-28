from fastapi import APIRouter, Depends, HTTPException, Query

from app.models.schemas import (
    AuthzDenialSummaryResponse,
    ClinicianActionRequest,
    ClinicianActionEvent,
    ClinicianActionResponse,
    FeedbackExportResponse,
    FeedbackMaterializeResponse,
    FeedbackRequest,
    FeedbackResponse,
    MatchFhirRequest,
    MatchFhirResponse,
    MatchRequest,
    MatchResponse,
    RunDetail,
    RunSummary,
    TrialDetailResponse,
)
from app.services.clinicaltrials import fetch_trial_detail
from app.services.clinician_actions import list_clinician_actions, record_clinician_action
from app.services.authz import require_roles
from app.services.authz_telemetry import summarize_authz_denials
from app.services.db import is_configured as db_is_configured
from app.services.feedback_export import export_feedback_summary
from app.services.feedback import record_feedback
from app.services.feedback_materialize import materialize_feedback_dataset
from app.services.fhir import extract_patient_profile
from app.services.matcher import run_match
from app.services.run_history import get_run_detail, get_run_summaries
from app.services.trial_detail import build_trial_detail_response


router = APIRouter()


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/v1/match", response_model=MatchResponse)
async def match_trials(request: MatchRequest) -> MatchResponse:
    return await run_match(profile=request.profile, options=request.options)


@router.post("/v1/match/fhir", response_model=MatchFhirResponse)
async def match_trials_fhir(request: MatchFhirRequest) -> MatchFhirResponse:
    bundle = request.bundle
    if bundle.get("resourceType") != "Bundle":
        raise HTTPException(
            status_code=400,
            detail={
                "code": "invalid_fhir_bundle",
                "message": "FHIR payload must be a Bundle resource.",
            },
        )
    entries = bundle.get("entry")
    if not isinstance(entries, list) or not entries:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "invalid_fhir_bundle",
                "message": "FHIR Bundle must contain at least one entry.",
            },
        )

    profile, extraction_summary = extract_patient_profile(request.bundle)
    if not profile.diagnoses:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "fhir_extraction_error",
                "message": "No Condition resources could be extracted into diagnoses.",
                "details": extraction_summary.model_dump(),
            },
        )
    response = await run_match(
        profile=profile,
        options=request.options,
        input_source="fhir",
        fhir_extraction_summary=extraction_summary.model_dump(),
    )
    return MatchFhirResponse(**response.model_dump(), fhir_extraction_summary=extraction_summary)


@router.get("/v1/runs", response_model=list[RunSummary])
async def list_runs(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[RunSummary]:
    if not db_is_configured():
        raise HTTPException(
            status_code=503,
            detail={
                "code": "persistence_not_configured",
                "message": "DATABASE_URL is not configured.",
            },
        )
    return get_run_summaries(limit=limit, offset=offset)


@router.get("/v1/runs/{run_id}", response_model=RunDetail)
async def get_run(run_id: str) -> RunDetail:
    if not db_is_configured():
        raise HTTPException(
            status_code=503,
            detail={
                "code": "persistence_not_configured",
                "message": "DATABASE_URL is not configured.",
            },
        )
    record = get_run_detail(run_id)
    if record is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "run_not_found",
                "message": f"Run '{run_id}' was not found.",
            },
        )
    return record


@router.post("/v1/feedback", response_model=FeedbackResponse)
async def submit_feedback(
    request: FeedbackRequest,
    role: str = Depends(require_roles({"physician", "crc", "admin"})),
) -> FeedbackResponse:
    del role
    return record_feedback(request)


@router.get("/v1/feedback/export", response_model=FeedbackExportResponse)
async def export_feedback(
    limit: int = Query(default=100, ge=1, le=500),
    role: str = Depends(require_roles({"physician", "crc", "admin", "read_only"})),
) -> FeedbackExportResponse:
    del role
    return export_feedback_summary(limit=limit)


@router.post("/v1/feedback/materialize", response_model=FeedbackMaterializeResponse)
async def materialize_feedback(
    limit: int = Query(default=5000, ge=1, le=50000),
    role: str = Depends(require_roles({"admin"})),
) -> FeedbackMaterializeResponse:
    del role
    return materialize_feedback_dataset(limit=limit)


@router.get("/v1/authz/denials/summary", response_model=AuthzDenialSummaryResponse)
async def get_authz_denial_summary(
    limit: int = Query(default=20, ge=1, le=100),
    role: str = Depends(require_roles({"admin", "read_only"})),
) -> AuthzDenialSummaryResponse:
    del role
    return summarize_authz_denials(limit=limit)


@router.get("/v1/trials/{nct_id}", response_model=TrialDetailResponse)
async def get_trial_detail(nct_id: str) -> TrialDetailResponse:
    study = await fetch_trial_detail(nct_id)
    if study is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "trial_not_found",
                "message": f"Trial '{nct_id}' was not found.",
            },
        )
    return build_trial_detail_response(study)


@router.post("/v1/actions", response_model=ClinicianActionResponse)
async def submit_clinician_action(
    request: ClinicianActionRequest,
    role: str = Depends(require_roles({"physician", "crc", "admin"})),
) -> ClinicianActionResponse:
    del role
    return record_clinician_action(request)


@router.get("/v1/actions", response_model=list[ClinicianActionEvent])
async def list_actions(
    run_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    role: str = Depends(require_roles({"physician", "crc", "admin", "read_only"})),
) -> list[ClinicianActionEvent]:
    del role
    return list_clinician_actions(run_id=run_id, limit=limit, offset=offset)
