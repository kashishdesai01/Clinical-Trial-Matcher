import test from "node:test";
import assert from "node:assert/strict";
import { SAMPLE_FHIR_BUNDLE, SAMPLE_PROFILE } from "../../constants/sampleData.js";
import {
  buildFhirPayload,
  buildProfilePayload,
  getFhirValidation,
  getNextAction,
  getOntologySignal,
  getProfileMissingFields,
  getResultMetrics,
  parseCsv
} from "../matcher.js";

const baseOptions = {
  maxResults: "10",
  minScore: "0.1",
  includeConflicts: true,
  includeNotYet: true,
  useSampleFallback: false
};

test("parseCsv trims values and drops empties", () => {
  assert.deepEqual(parseCsv("a, b, ,c"), ["a", "b", "c"]);
});

test("buildProfilePayload maps intake fields", () => {
  const payload = buildProfilePayload(SAMPLE_PROFILE, baseOptions);

  assert.equal(payload.profile.patient_id_hash, "sha256-demo");
  assert.equal(payload.profile.age, 63);
  assert.equal(payload.profile.diagnoses[0].code, "C34.90");
  assert.equal(payload.profile.biomarkers[0].gene, "EGFR");
  assert.equal(payload.options.max_results, 10);
  assert.deepEqual(payload.options.statuses, ["RECRUITING", "NOT_YET_RECRUITING"]);
});

test("buildFhirPayload maps options and bundle", () => {
  const payload = buildFhirPayload(SAMPLE_FHIR_BUNDLE, baseOptions);

  assert.equal(payload.bundle.resourceType, "Bundle");
  assert.equal(payload.options.min_score, 0.1);
});

test("getProfileMissingFields identifies required intake gaps", () => {
  const missing = getProfileMissingFields({ ...SAMPLE_PROFILE, age: "", diagnosisText: "" });
  assert.deepEqual(missing, ["Age", "Diagnosis Text"]);
});

test("getFhirValidation validates bundle JSON", () => {
  assert.equal(getFhirValidation(JSON.stringify(SAMPLE_FHIR_BUNDLE)).valid, true);
  assert.equal(getFhirValidation("{invalid").valid, false);
  assert.equal(getFhirValidation("{}").error, "FHIR must be a Bundle resource");
});

test("getResultMetrics aggregates trial metrics", () => {
  const result = {
    matches: [
      {
        match_score: 0.9,
        parsed_criteria: [{ parsed_criterion_id: "1" }],
        unknown_requirements: ["labA"],
        criteria_evidence: [
          { hard_exclusion: true, result: "not_met" },
          { hard_exclusion: false, result: "met" }
        ]
      },
      {
        match_score: 0.7,
        parsed_criteria: [],
        unknown_requirements: [],
        criteria_evidence: [{ hard_exclusion: false, result: "met" }]
      }
    ]
  };

  const metrics = getResultMetrics(result);
  assert.equal(metrics.totalTrials, 2);
  assert.equal(metrics.hardConflicts, 1);
  assert.equal(metrics.unknowns, 1);
  assert.equal(metrics.evidenceRows, 3);
  assert.equal(metrics.traceableTrials, 1);
  assert.equal(metrics.avgScore, 80);
});

test("getOntologySignal reports structured profile and fhir modes", () => {
  const profileSignal = getOntologySignal({
    mode: "profile",
    form: SAMPLE_PROFILE,
    fhirText: ""
  });
  assert.match(profileSignal, /ICD mapped/);

  const fhirSignal = getOntologySignal({
    mode: "fhir",
    form: SAMPLE_PROFILE,
    fhirText: JSON.stringify(SAMPLE_FHIR_BUNDLE)
  });
  assert.match(fhirSignal, /FHIR Bundle valid/);
});

test("getNextAction prioritizes connectivity then validation then review", () => {
  assert.equal(
    getNextAction({ apiHealth: "offline", missingRequirements: [], result: null }),
    "Restore API connectivity to enable matching."
  );
  assert.match(
    getNextAction({ apiHealth: "online", missingRequirements: ["Age"], result: null }),
    /Resolve: Age/
  );
  assert.equal(
    getNextAction({ apiHealth: "online", missingRequirements: [], result: { matches: [] } }),
    "Run matching to generate an explainable trial shortlist."
  );
});
