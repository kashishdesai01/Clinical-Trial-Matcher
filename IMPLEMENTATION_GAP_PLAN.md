# Clinical Trial Matcher - Spec Gap Execution Plan

This checklist maps the current implementation to the February 2025 spec and tracks remaining work.

## Phase 0 - Foundations
- [x] FastAPI service scaffold and typed schemas
- [x] Docker compose for API + Postgres + Frontend
- [x] ClinicalTrials.gov v2 client integration
- [x] Redis cache layer (24h TTL by query hash; in-memory fallback available)
- [x] Circuit breaker and backoff policy enforcement (explicit thresholds)

## Phase 1 - Intake and Normalization
- [x] Structured JSON intake (`/v1/match`)
- [x] FHIR intake (`/v1/match/fhir`) for Patient, Condition, Observation, MedicationRequest
- [x] Initial ontology normalization bootstrap (ICD10 heuristics + normalization warnings)
- [x] Heuristic LOINC and RxNorm mapping with confidence summary in match response
- [x] SNOMED + MeSH external adapter integration (optional runtime toggle)
- [x] Confidence-scored ontology traces per entity in normalization summary
- [ ] Production-grade ontology mapping services (authoritative terminology servers + retry governance)

## Phase 2 - Matching Engine
- [x] Criteria parsing (rule-based extraction for age/ECOG/biomarker/lab/time/prior therapy/comorbidity)
- [x] Deterministic criterion evaluator with hard exclusion handling
- [x] Score breakdown object added to each trial match
- [ ] Advanced parser stack (scispaCy + BioBERT + NegEx)
- [ ] Embedding-based semantic criterion matching and calibration

## Phase 3 - Explainability and Audit
- [x] Criterion evidence trace and parsed criteria trace IDs
- [x] Plain-language explanation per trial
- [x] Immutable append-only audit hash chain
- [x] Match run persistence and retrieval (`/v1/runs`, `/v1/runs/{run_id}`)
- [ ] Full tool-call transcript and latency hash logs per run
- [ ] Amendment detection for trial criteria drift

## Phase 4 - Product API Surface
- [x] `/v1/match`
- [x] `/v1/match/fhir`
- [x] `/v1/feedback`
- [x] `/v1/trials/{nct_id}` detailed trial endpoint
- [x] Feedback export summary endpoint with invalid-event quality checks (`/v1/feedback/export`)
- [x] Feedback dataset materialization endpoint with lineage metadata (`/v1/feedback/materialize`)
- [x] Optional in-app scheduled feedback materialization automation + retention policy

## Phase 5 - Security and Compliance
- [x] PII-minimized profile handling (hashed patient ID)
- [ ] RBAC + OAuth2/PKCE + MFA
- [ ] Immutable WORM audit storage policy and retention controls
- [ ] mTLS service-to-service and centralized SIEM integration
- [ ] PHI log scanner and dependency supply-chain policy gates

## Phase 6 - EHR and Clinical Workflow
- [ ] SMART-on-FHIR launch support
- [ ] HL7 v2 / C-CDA ingestion adapters
- [x] Clinician action logging endpoint (viewed/bookmarked/actioned/dismissed)
- [ ] Pilot workflow and sign-off controls

## Phase 7 - Validation and Operations
- [x] Backend unit/integration tests
- [x] Frontend unit tests for matcher utilities
- [ ] Parser accuracy benchmark harness (F1 on curated set)
- [ ] Rank correlation study harness vs clinician gold labels
- [ ] Load/performance test suite and SLO dashboard
- [ ] OpenTelemetry tracing and alerting

## Immediate Next Build Targets
1. [x] Add auth policy telemetry dashboard summaries from denial logs.
2. [x] Add optional user-role/API-key controls in frontend settings for protected endpoints.
3. [x] Add richer terminology provenance in API responses (source URL/id per mapping).

## Next Targets
1. Production-grade ontology mapping services (authoritative terminology servers + retry governance).
2. Advanced parser stack (scispaCy + BioBERT + NegEx).
3. Parser/ranker benchmark harnesses for objective quality reporting.
