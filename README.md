# Clinical Trial Matcher (MVP)

Safety-first clinical trial matching API focused on NSCLC (v1 wedge).

## What is implemented
- FastAPI service with `/v1/match` endpoint
- Deterministic eligibility and exclusion checks (not LLM-driven)
- Structured eligibility criteria parser (inclusion/exclusion predicate extraction)
- Predicate-level traceability (`parsed_criteria` + evidence links)
- Composite score breakdown (`score_breakdown`) with confidence label per trial
- Bootstrap ontology normalization layer with `normalisation_warnings`
- Ontology mapping summary in response (`normalisation_summary`) including confidence aggregate
- Optional SNOMED/MeSH external adapters with per-entity confidence traces
- Mapping provenance in normalization traces (`source_id` + `source_url` per mapped entity)
- Basic numeric lab and time-window criterion evaluation
- ULN-aware lab thresholds and unit conversion for common lab units
- ClinicalTrials.gov v2 live retrieval wrapper
- Client-side rate limiting + exponential backoff + circuit breaker for trial retrieval
- Redis-backed 24h trial cache (with in-memory fallback when Redis is unavailable)
- Local sample-trial fallback when live API is unavailable
- Explainable evidence output per criterion
- Trial detail drill-down endpoint with parsed criteria, contacts/sites, and evidence links
- Auth denial telemetry summary endpoint (`/v1/authz/denials/summary`)

## Quick start
1. Create a virtual environment and install:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

Optional: enable Postgres persistence
```bash
export DATABASE_URL="postgresql+psycopg://postgres:postgres@localhost:5432/clinical_trial_matcher"
```

Optional: enable Redis trial cache
```bash
export REDIS_URL="redis://localhost:6379/0"
```

Optional: enable external ontology adapters (SNOMED/MeSH lookups)
```bash
export ONTOLOGY_EXTERNAL_ENABLED=true
export ONTOLOGY_EXTERNAL_TIMEOUT_SECONDS=2.5
```

Optional: enable role-based auth guards for feedback/action endpoints
```bash
export AUTH_GUARDS_ENABLED=true
export API_ACCESS_KEY="replace-me"
```

Optional: enable automated feedback dataset materialization
```bash
export FEEDBACK_MATERIALIZE_AUTOMATION=true
export FEEDBACK_MATERIALIZE_INTERVAL_SECONDS=21600
export FEEDBACK_MATERIALIZE_LIMIT_ROWS=5000
export FEEDBACK_DATASET_RETENTION_MAX_FILES=50
```

2. Run migrations:
```bash
alembic upgrade head
```

3. Run server:
```bash
uvicorn app.main:app --reload
```

4. Open docs:
- `http://127.0.0.1:8000/docs`

5. Call matcher:
```bash
curl -X POST "http://127.0.0.1:8000/v1/match" \
  -H "Content-Type: application/json" \
  --data @examples/nsclc_request.json
```

6. Call FHIR matcher:
```bash
curl -X POST "http://127.0.0.1:8000/v1/match/fhir" \
  -H "Content-Type: application/json" \
  --data @examples/fhir_request.json
```

7. Query persisted run history (requires `DATABASE_URL`):
```bash
curl "http://127.0.0.1:8000/v1/runs?limit=20&offset=0"
curl "http://127.0.0.1:8000/v1/runs/<run_id>"
```

8. Submit physician feedback:
```bash
curl -X POST "http://127.0.0.1:8000/v1/feedback" \
  -H "Content-Type: application/json" \
  -d '{"run_id":"<run_id>","nct_id":"NCT00000000","feedback":"accepted","notes":"Relevant for this patient."}'
```

9. Get parsed trial detail by NCT ID:
```bash
curl "http://127.0.0.1:8000/v1/trials/NCT_DEMO_001"
```

10. Export feedback summary for offline tuning:
```bash
curl "http://127.0.0.1:8000/v1/feedback/export?limit=100"
```

11. Record clinician action event:
```bash
curl -X POST "http://127.0.0.1:8000/v1/actions" \
  -H "Content-Type: application/json" \
  -d '{"run_id":"<run_id>","nct_id":"NCT_DEMO_001","action":"bookmarked","notes":"Review later."}'
```

List clinician action events:
```bash
curl "http://127.0.0.1:8000/v1/actions?run_id=<run_id>&limit=20"
```

12. Get auth denial telemetry summary:
```bash
curl "http://127.0.0.1:8000/v1/authz/denials/summary?limit=20"
```

13. Materialize feedback dataset for model-training handoff:
```bash
curl -X POST "http://127.0.0.1:8000/v1/feedback/materialize?limit=5000"
```

14. Create a new migration revision:
```bash
alembic revision --autogenerate -m "describe_change"
alembic upgrade head
```

## Docker Compose
Run API + Postgres + React frontend with one command:
```bash
docker compose up --build
```

Then open:
- Frontend UI: `http://127.0.0.1:5173`
- API docs: `http://127.0.0.1:8000/docs`

Stop and remove containers:
```bash
docker compose down
```

Remove containers + DB volume:
```bash
docker compose down -v
```

## Example request
```json
{
  "profile": {
    "patient_id_hash": "sha256-demo",
    "age": 63,
    "sex": "F",
    "diagnoses": [{"code_system":"ICD10","code":"C34.90","text":"Non-small cell lung cancer"}],
    "stage": "IV",
    "ecog": 1,
    "biomarkers": [{"gene":"EGFR","variant":"L858R","status":"positive"}],
    "labs": [],
    "therapies": [{"name":"Osimertinib"}],
    "comorbidities": []
  },
  "options": {
    "max_results": 10,
    "include_conflicts": true,
    "use_sample_data_on_failure": true
  }
}
```

## React Frontend (separate app)
Location:
- `frontend/`

Run locally without Docker:
```bash
cd frontend
npm install
npm run dev
```

Frontend environment variable:
- `VITE_API_BASE_URL` defaults to `http://127.0.0.1:8000`

Frontend auth context:
- Sidebar includes optional `x-user-role` and `x-api-key` controls.
- These headers are attached to protected endpoints (actions/feedback/auth telemetry).

## Notes
- This project is decision support only and not medical advice.
- The matching logic is deliberately conservative and transparent.
- Audit records are appended to `audit/match_runs.jsonl` with hash-chain linking (`prev_hash`).
- API errors use a standard shape:
```json
{
  "error": {
    "code": "validation_error",
    "message": "Request validation failed.",
    "details": []
  }
}
```
