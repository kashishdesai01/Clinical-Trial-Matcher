export function parseCsv(value) {
  return value
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

export function buildProfilePayload(form, options) {
  const biomarkers = parseCsv(form.biomarkersText).map((item) => {
    const [geneRaw, variantRaw, statusRaw] = item.split(":").map((value) => (value || "").trim());
    return {
      gene: geneRaw || "UNKNOWN",
      variant: variantRaw || null,
      status: statusRaw || "unknown"
    };
  });

  const therapies = parseCsv(form.therapiesText).map((name) => ({ name }));
  const comorbidities = parseCsv(form.comorbiditiesText).map((text) => ({ text }));
  const labs = parseCsv(form.labsText).map((entry) => {
    const [nameRaw, valueRaw, unitRaw] = entry.split("|").map((part) => (part || "").trim());
    const parsedValue = Number(valueRaw);
    return {
      name: nameRaw || "Unknown Lab",
      value: Number.isFinite(parsedValue) ? parsedValue : null,
      unit: unitRaw || null
    };
  });

  return {
    profile: {
      patient_id_hash: form.patientIdHash,
      age: Number(form.age),
      sex: form.sex,
      diagnoses: [
        {
          code_system: "ICD10",
          code: form.diagnosisCode || null,
          text: form.diagnosisText
        }
      ],
      stage: form.stage || null,
      ecog: form.ecog ? Number(form.ecog) : null,
      biomarkers,
      therapies,
      labs,
      comorbidities
    },
    options: {
      max_results: Number(options.maxResults),
      min_score: Number(options.minScore),
      include_conflicts: options.includeConflicts,
      statuses: options.includeNotYet ? ["RECRUITING", "NOT_YET_RECRUITING"] : ["RECRUITING"],
      use_sample_data_on_failure: options.useSampleFallback
    }
  };
}

export function buildFhirPayload(fhirBundle, options) {
  return {
    bundle: fhirBundle,
    options: {
      max_results: Number(options.maxResults),
      min_score: Number(options.minScore),
      include_conflicts: options.includeConflicts,
      statuses: options.includeNotYet ? ["RECRUITING", "NOT_YET_RECRUITING"] : ["RECRUITING"],
      use_sample_data_on_failure: options.useSampleFallback
    }
  };
}

export function getErrorMessage(payload, fallback = "Request failed.") {
  if (payload && typeof payload === "object" && payload.error && payload.error.message) {
    return payload.error.message;
  }
  return fallback;
}

export function getProfileMissingFields(form) {
  const missing = [];
  if (!form.patientIdHash.trim()) missing.push("Patient Hash");
  if (!form.age || Number(form.age) <= 0) missing.push("Age");
  if (!form.sex.trim()) missing.push("Sex");
  if (!form.diagnosisText.trim()) missing.push("Diagnosis Text");
  return missing;
}

export function getFhirValidation(fhirText) {
  if (!fhirText.trim()) return { valid: false, error: "FHIR Bundle JSON" };

  try {
    const parsed = JSON.parse(fhirText);
    if (!parsed || parsed.resourceType !== "Bundle") {
      return { valid: false, error: "FHIR must be a Bundle resource" };
    }
    return { valid: true, error: "" };
  } catch {
    return { valid: false, error: "FHIR JSON formatting" };
  }
}

export function getWorkflowSteps({ mode, intakeStarted, isPayloadReady, isSubmitting, result }) {
  const runCompleted = Boolean(result?.run_id);
  const reviewCompleted = Boolean(result?.matches?.length);

  return [
    {
      id: "intake",
      label: "Intake",
      description: mode === "profile" ? "Demographics and diagnosis" : "FHIR bundle input",
      state: intakeStarted ? "complete" : "active"
    },
    {
      id: "validate",
      label: "Validate",
      description: isPayloadReady ? "Required fields complete" : "Resolve missing inputs",
      state: isPayloadReady ? "complete" : intakeStarted ? "active" : "pending"
    },
    {
      id: "run",
      label: "Run",
      description: isSubmitting ? "Matching in progress" : "Submit to trial matcher",
      state: runCompleted ? "complete" : isPayloadReady ? "active" : "pending"
    },
    {
      id: "review",
      label: "Review",
      description: reviewCompleted ? "Ranked trials ready" : "Review explanations and conflicts",
      state: reviewCompleted ? "complete" : runCompleted ? "active" : "pending"
    }
  ];
}

export function getResultMetrics(result) {
  const matches = result?.matches || [];
  const hardConflicts = matches.reduce(
    (count, match) => count + match.criteria_evidence.filter((item) => item.hard_exclusion && item.result === "not_met").length,
    0
  );
  const unknowns = matches.reduce((count, match) => count + (match.unknown_requirements?.length || 0), 0);
  const evidenceRows = matches.reduce((count, match) => count + (match.criteria_evidence?.length || 0), 0);
  const avgScore =
    matches.length > 0
      ? Math.round((matches.reduce((score, match) => score + (match.match_score || 0), 0) / matches.length) * 100)
      : null;
  const traceableTrials = matches.filter((match) => (match.parsed_criteria?.length || 0) > 0).length;

  return { hardConflicts, unknowns, evidenceRows, avgScore, traceableTrials, totalTrials: matches.length };
}

export function getOntologySignal({ mode, form, fhirText }) {
  if (mode === "profile") {
    const biomarkerCount = parseCsv(form.biomarkersText).length;
    const therapyCount = parseCsv(form.therapiesText).length;
    const hasIcd = Boolean(form.diagnosisCode.trim());
    return hasIcd
      ? `ICD mapped · ${biomarkerCount} biomarkers · ${therapyCount} therapies`
      : `ICD missing · ${biomarkerCount} biomarkers · ${therapyCount} therapies`;
  }

  try {
    const parsed = JSON.parse(fhirText);
    const entries = Array.isArray(parsed.entry) ? parsed.entry : [];
    const codedConditions = entries.filter(
      (item) =>
        item?.resource?.resourceType === "Condition" &&
        Array.isArray(item?.resource?.code?.coding) &&
        item.resource.code.coding.length > 0
    ).length;
    return `FHIR Bundle valid · ${entries.length} entries · ${codedConditions} coded conditions`;
  } catch {
    return "FHIR Bundle invalid";
  }
}

export function getNextAction({ apiHealth, missingRequirements, result }) {
  if (apiHealth !== "online") return "Restore API connectivity to enable matching.";
  if (missingRequirements.length) return `Resolve: ${missingRequirements.join(", ")}.`;
  if (!result?.matches?.length) return "Run matching to generate an explainable trial shortlist.";
  return "Review top trials and open Evidence & parser trace before decision handoff.";
}
