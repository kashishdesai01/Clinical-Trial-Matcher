from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class Sex(str, Enum):
    M = "M"
    F = "F"
    O = "O"


class BiomarkerStatus(str, Enum):
    POSITIVE = "positive"
    NEGATIVE = "negative"
    UNKNOWN = "unknown"


class EligibilityStatus(str, Enum):
    ELIGIBLE = "eligible"
    INELIGIBLE = "ineligible"
    NEEDS_REVIEW = "needs_review"


class CriterionResult(str, Enum):
    MET = "met"
    NOT_MET = "not_met"
    UNKNOWN = "unknown"


class MatchConfidenceLabel(str, Enum):
    HIGH = "high_confidence"
    PROBABLE = "probable_match"
    POSSIBLE = "possible_match"


class FeedbackSignal(str, Enum):
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    REFERRED = "referred"


class ClinicianActionType(str, Enum):
    VIEWED = "viewed"
    BOOKMARKED = "bookmarked"
    ACTIONED = "actioned"
    DISMISSED = "dismissed"


class Diagnosis(BaseModel):
    code_system: str | None = None
    code: str | None = None
    text: str = Field(min_length=1)


class Biomarker(BaseModel):
    gene: str
    variant: str | None = None
    status: BiomarkerStatus = BiomarkerStatus.UNKNOWN


class LabResult(BaseModel):
    loinc: str | None = None
    name: str
    value: float | None = None
    unit: str | None = None
    date: str | None = None
    reference_lower: float | None = None
    reference_upper: float | None = None


class Therapy(BaseModel):
    rxnorm: str | None = None
    name: str
    start: str | None = None
    end: str | None = None


class Comorbidity(BaseModel):
    code_system: str | None = None
    code: str | None = None
    text: str


class Location(BaseModel):
    lat: float
    lon: float
    radius_km: float = 100.0


class PatientProfile(BaseModel):
    patient_id_hash: str = Field(min_length=1)
    age: int = Field(ge=0, le=120)
    sex: Sex
    diagnoses: list[Diagnosis] = Field(min_length=1)
    stage: str | None = None
    ecog: int | None = Field(default=None, ge=0, le=5)
    biomarkers: list[Biomarker] = Field(default_factory=list)
    labs: list[LabResult] = Field(default_factory=list)
    therapies: list[Therapy] = Field(default_factory=list)
    comorbidities: list[Comorbidity] = Field(default_factory=list)
    location: Location | None = None


class MatchOptions(BaseModel):
    max_results: int = Field(default=10, ge=1, le=50)
    min_score: float = Field(default=0.0, ge=0.0, le=1.0)
    include_conflicts: bool = True
    statuses: list[str] = Field(default_factory=lambda: ["RECRUITING"])
    phases: list[str] | None = None
    use_sample_data_on_failure: bool = True


class MatchRequest(BaseModel):
    profile: PatientProfile
    options: MatchOptions = Field(default_factory=MatchOptions)


class MatchFhirRequest(BaseModel):
    bundle: dict
    options: MatchOptions = Field(default_factory=MatchOptions)


class CriterionEvidence(BaseModel):
    criterion_id: str
    parsed_criterion_id: str | None = None
    trial_text: str
    patient_value: str
    result: CriterionResult
    source: str
    hard_exclusion: bool = False


class ParsedCriterionTrace(BaseModel):
    parsed_criterion_id: str
    section: str
    criterion_type: str
    raw_text: str
    entity: str | None = None
    operator: str | None = None
    min_value: float | None = None
    max_value: float | None = None
    unit: str | None = None


class TrialSite(BaseModel):
    facility: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    country: str | None = None
    status: str | None = None
    latitude: float | None = None
    longitude: float | None = None


class TrialContact(BaseModel):
    name: str | None = None
    role: str | None = None
    phone: str | None = None
    email: str | None = None


class ScoreBreakdown(BaseModel):
    diagnosis_condition_match: float = Field(ge=0.0, le=1.0)
    eligibility_criteria_coverage: float = Field(ge=0.0, le=1.0)
    biomarker_genomic_match: float = Field(ge=0.0, le=1.0)
    phase_treatment_alignment: float = Field(ge=0.0, le=1.0)
    geographic_logistical_fit: float = Field(ge=0.0, le=1.0)
    confidence_label: MatchConfidenceLabel


class TrialMatch(BaseModel):
    nct_id: str
    title: str
    phase: str
    status: str
    eligibility_status: EligibilityStatus
    match_score: float
    score_breakdown: ScoreBreakdown | None = None
    hard_exclusion_triggered: bool
    parsed_criteria: list[ParsedCriterionTrace]
    criteria_evidence: list[CriterionEvidence]
    unknown_requirements: list[str]
    explanation: str
    last_updated: str | None = None


class StatusSummary(BaseModel):
    eligible: int = 0
    ineligible: int = 0
    needs_review: int = 0


class MatchResponse(BaseModel):
    run_id: str
    processed_at: datetime
    total_candidates_evaluated: int
    status_summary: StatusSummary
    normalisation_summary: dict = Field(default_factory=dict)
    normalisation_warnings: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    matches: list[TrialMatch]
    audit_record_hash: str | None = None
    audit_log_path: str | None = None


class TrialDetailResponse(BaseModel):
    nct_id: str
    title: str
    official_title: str | None = None
    phase: str = "UNKNOWN"
    sponsor: str | None = None
    status: str = "UNKNOWN"
    last_updated: str | None = None
    protocol_amendment_date: str | None = None
    eligibility_text: str = ""
    evidence_links: list[str] = Field(default_factory=list)
    parsed_criteria: list[ParsedCriterionTrace] = Field(default_factory=list)
    sites: list[TrialSite] = Field(default_factory=list)
    contacts: list[TrialContact] = Field(default_factory=list)


class FhirExtractionSummary(BaseModel):
    resources_processed: int = 0
    diagnoses_extracted: int = 0
    biomarkers_extracted: int = 0
    therapies_extracted: int = 0
    labs_extracted: int = 0
    ecog_found: bool = False
    warnings: list[str] = Field(default_factory=list)


class MatchFhirResponse(MatchResponse):
    fhir_extraction_summary: FhirExtractionSummary


class RunSummary(BaseModel):
    run_id: str
    processed_at: datetime
    input_source: str
    total_candidates_evaluated: int
    status_summary: StatusSummary
    audit_record_hash: str | None = None


class RunDetail(RunSummary):
    options: dict
    warnings: list[str]
    matches: list[TrialMatch]
    fhir_extraction_summary: dict | None = None


class FeedbackRequest(BaseModel):
    run_id: str = Field(min_length=1)
    nct_id: str = Field(min_length=1)
    feedback: FeedbackSignal
    notes: str | None = Field(default=None, max_length=2000)
    metadata: dict = Field(default_factory=dict)


class FeedbackResponse(BaseModel):
    feedback_id: str
    recorded_at: datetime
    message: str


class FeedbackExportItem(BaseModel):
    nct_id: str
    total_events: int = 0
    accepted: int = 0
    rejected: int = 0
    referred: int = 0
    acceptance_rate: float = Field(ge=0.0, le=1.0)


class FeedbackExportResponse(BaseModel):
    generated_at: datetime
    total_events: int
    invalid_events: int
    items: list[FeedbackExportItem]


class FeedbackMaterializeResponse(BaseModel):
    dataset_id: str
    generated_at: datetime
    output_path: str
    metadata_path: str
    total_rows: int
    invalid_rows: int


class ClinicianActionRequest(BaseModel):
    run_id: str = Field(min_length=1)
    nct_id: str = Field(min_length=1)
    action: ClinicianActionType
    notes: str | None = Field(default=None, max_length=2000)
    metadata: dict = Field(default_factory=dict)


class ClinicianActionResponse(BaseModel):
    action_id: str
    recorded_at: datetime
    message: str


class ClinicianActionEvent(BaseModel):
    action_id: str
    recorded_at: datetime
    run_id: str
    nct_id: str
    action: ClinicianActionType
    notes: str | None = None
    metadata: dict = Field(default_factory=dict)


class AuthzDenialSummaryItem(BaseModel):
    key: str
    count: int = 0


class AuthzDenialSummaryResponse(BaseModel):
    generated_at: datetime
    total_events: int = 0
    by_reason: list[AuthzDenialSummaryItem] = Field(default_factory=list)
    by_path: list[AuthzDenialSummaryItem] = Field(default_factory=list)
