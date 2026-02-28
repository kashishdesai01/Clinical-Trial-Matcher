# Clinical Trial Matcher
## Revised Product Spec (V1 Wedge + V2 Expansion)

Version: 2.0 (Revision)  
Date: 2026-02-28  
Intended audience: engineering, product, clinical advisors

## 1. Product Positioning
Clinical Trial Matcher is a clinician-facing decision-support system that maps a patient profile to potentially eligible trials from ClinicalTrials.gov, highlights exclusion conflicts, and explains the reasoning with traceable evidence.

This revision uses a **wedge strategy**:
- V1: one high-impact domain (NSCLC oncology) for maximum accuracy and defensibility.
- V2: expand to additional oncology domains using the same core engine and domain rule packs.

## 2. Why Single-Domain First (Without Getting Stuck)
Single-domain V1 is a quality strategy, not a scope dead-end.

Benefits:
- Higher eligibility precision and lower exclusion false negatives.
- Faster clinical validation with realistic datasets.
- Stronger portfolio signal: safety, rigor, and explainability over broad but shallow coverage.

Anti-lock-in design:
- Keep core schemas domain-agnostic.
- Externalize domain knowledge into versioned rule packs.
- Add new diseases by adding rules and ontology mappings, not re-architecting core services.

## 3. V1 Scope (NSCLC)

### 3.1 In Scope
- Adult NSCLC trials from ClinicalTrials.gov (`RECRUITING` + optional `NOT_YET_RECRUITING`).
- Input from structured JSON and HL7 FHIR R4 bundle extraction.
- Deterministic eligibility checks for:
  - Age, sex, diagnosis/stage, ECOG
  - Biomarkers (EGFR exon 19 del, L858R, ALK, ROS1, KRAS G12C, BRAF V600E, MET exon14, RET)
  - Prior systemic therapy requirements
  - Lab thresholds (core liver/renal/hematologic checks where explicitly parseable)
  - Key medication and comorbidity exclusions where codified
- Output classification:
  - `eligible`
  - `ineligible`
  - `needs_review`
- Explainability with evidence references per criterion.

### 3.2 Out of Scope for V1
- Free-text note ingestion as primary input (can be optional beta path).
- Pan-cancer/general medicine support.
- Autonomous referral/workflow automation.

## 4. Safety-First Decision Architecture

### 4.1 Deterministic Core + LLM for Wording Only
1. Retrieve candidate studies via ontology-expanded search.
2. Parse and normalize eligibility criteria into structured predicates.
3. Evaluate patient vs predicates using deterministic rule logic.
4. Assign eligibility status (`eligible` / `ineligible` / `needs_review`).
5. Compute ranking score only for non-hard-excluded candidates.
6. Generate natural-language rationale from structured evidence only.

Rule: **LLM does not decide eligibility**.  
LLM responsibility: wording and summarization only.

### 4.2 Missing Data Handling
Each criterion gets one of:
- `met`
- `not_met`
- `unknown`

Unknown criteria drive `needs_review` and produce a checklist of missing data needed to resolve status.

### 4.3 Hard Exclusion Policy
If any hard exclusion criterion is `not_met` with high-confidence parse, mark trial:
- `ineligible` (default)
- optional surfaced under "excluded matches" for transparency

Hard exclusions are never overridden by ranking score.

## 5. Data Contracts (V1)

### 5.1 Input (Simplified)
```json
{
  "patient_id_hash": "sha256...",
  "age": 63,
  "sex": "F",
  "diagnoses": [{"code_system":"ICD10","code":"C34.90","text":"NSCLC"}],
  "stage": "IV",
  "ecog": 1,
  "biomarkers": [{"gene":"EGFR","variant":"L858R","status":"positive"}],
  "labs": [{"loinc":"2160-0","name":"Creatinine","value":1.1,"unit":"mg/dL","date":"2026-02-20"}],
  "therapies": [{"rxnorm":"...", "name":"Osimertinib", "start":"2025-09-01", "end":"2026-01-15"}],
  "comorbidities": [{"code_system":"SNOMED","code":"...","text":"Autoimmune hepatitis"}],
  "location": {"lat": 37.78, "lon": -122.42, "radius_km": 80}
}
```

### 5.2 Output (Key Changes)
```json
{
  "run_id": "uuid",
  "status_summary": {"eligible": 5, "needs_review": 3, "ineligible": 14},
  "matches": [
    {
      "nct_id": "NCT...",
      "eligibility_status": "eligible",
      "match_score": 0.87,
      "hard_exclusion_triggered": false,
      "criteria_evidence": [
        {
          "criterion_id": "inc_03",
          "trial_text": "Age >= 18",
          "patient_value": "63",
          "result": "met",
          "source": "profile.age"
        }
      ],
      "unknown_requirements": [],
      "explanation": "..."
    }
  ]
}
```

## 6. Ranking Model (Post-Eligibility)
Score only supports ranking among clinically viable options.

Proposed feature groups:
- Condition alignment (exact/subsumed ontology overlap)
- Biomarker fit
- Prior-treatment alignment
- Site proximity/logistics
- Data completeness confidence

Calibration:
- Use logistic calibration/isotonic calibration over labeled cases.
- Report calibrated score + confidence bucket.

## 7. Retrieval Strategy for ClinicalTrials.gov
- Use `/api/v2/studies` with field projection.
- Query expansion: ICD/SNOMED/MeSH synonyms for NSCLC.
- Filter by status and phase.
- Cache responses with TTL and freshness metadata.
- Persist source snapshot hash per run for audit reproducibility.

Clarified wording:
- Use **near real-time retrieval with freshness policy** (not absolute real-time).

## 8. Explainability and Audit

### 8.1 Required Explainability Elements
- Per-trial criterion table: trial criterion, patient evidence, result (`met/not_met/unknown`), confidence.
- Exclusion conflict block with explicit disqualifying criteria.
- Missing-data checklist for `needs_review`.

### 8.2 Audit Record (Immutable)
- `run_id`, model/rule version, ontology version
- source trial snapshot hashes + retrieval timestamp
- full criterion evaluation trace
- explanation generation prompt/template version
- clinician action events

## 9. Evaluation Plan (V1)

### 9.1 Primary Metrics
- Exclusion false negative rate (target as low as possible; safety KPI)
- Recall@10 for truly eligible trials
- Precision@10 for suggested eligible/needs_review
- Agreement with clinician panel (Kendall tau / pairwise preference)
- Rate of `needs_review` due to missing data

### 9.2 Validation Setup
- Retrospective, de-identified NSCLC cases.
- 2-3 oncologists adjudicate eligibility on sampled trial sets.
- Error taxonomy tracking:
  - parsing error
  - ontology mapping error
  - rule logic error
  - missing-data ambiguity

## 10. V2 Expansion Strategy
Add domain packs sequentially:
1. Breast cancer
2. Colorectal cancer
3. Melanoma

Each domain pack includes:
- ontology expansions and synonym sets
- biomarker dictionaries
- rule templates and exclusions
- domain-specific test suites + gold cases

Promotion gate for each new domain:
- pass exclusion safety threshold
- pass clinician agreement floor
- stable latency and uptime targets

## 11. Practical 8-Week MVP Plan
1. Week 1: project scaffolding, schemas, trial API client, cache.
2. Week 2: NSCLC retrieval expansion and filtering.
3. Week 3: eligibility parser baseline + predicate schema.
4. Week 4: deterministic rule engine + hard exclusions.
5. Week 5: ranking model and calibration baseline.
6. Week 6: explanation layer with evidence binding.
7. Week 7: evaluation harness + clinician review workflow.
8. Week 8: polish UI/API, audit logs, and demo cases.

## 12. Portfolio Messaging
Emphasize:
- Safety-first architecture for clinical decision support.
- Deterministic eligibility engine with transparent evidence.
- Domain wedge strategy that improves quality before scaling.
- Measurable validation with clinician-grounded metrics.

Avoid overstating:
- Do not market as autonomous medical decision-maker.
- Do not claim HIPAA/regulated compliance unless controls are implemented and verified.
