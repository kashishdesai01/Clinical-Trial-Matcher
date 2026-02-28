import { useCallback, useMemo, useState } from "react";
import { SAMPLE_FHIR_BUNDLE, SAMPLE_PROFILE } from "../constants/sampleData";
import {
  buildFhirPayload,
  buildProfilePayload,
  getErrorMessage,
  getFhirValidation,
  getOntologySignal,
  getProfileMissingFields,
  getResultMetrics,
  getWorkflowSteps
} from "../utils/matcher";

/**
 * Coordinates intake state, match execution, and derived UI view-models.
 * @param {{ apiBase: string, apiHealth: string, onRunCompleted?: (runId: string) => void }} config
 */
export default function useMatcher({ apiBase, apiHealth, onRunCompleted }) {
  const [mode, setMode] = useState("profile");
  const [form, setForm] = useState(SAMPLE_PROFILE);
  const [options, setOptions] = useState({
    maxResults: "10",
    minScore: "0.0",
    includeConflicts: true,
    includeNotYet: true,
    useSampleFallback: true
  });
  const [fhirText, setFhirText] = useState(JSON.stringify(SAMPLE_FHIR_BUNDLE, null, 2));

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [expandedMatchIds, setExpandedMatchIds] = useState(() => new Set());

  const summary = useMemo(() => {
    if (!result?.status_summary) return null;
    return result.status_summary;
  }, [result]);

  const profileMissing = useMemo(() => getProfileMissingFields(form), [form]);
  const fhirValidation = useMemo(() => getFhirValidation(fhirText), [fhirText]);
  const isPayloadReady = mode === "profile" ? profileMissing.length === 0 : fhirValidation.valid;
  const missingRequirements = mode === "profile" ? profileMissing : fhirValidation.valid ? [] : [fhirValidation.error];
  const canRun = !isSubmitting && apiHealth === "online" && isPayloadReady;

  const intakeStarted =
    mode === "profile"
      ? Boolean(form.patientIdHash.trim() || form.diagnosisText.trim() || form.age)
      : Boolean(fhirText.trim());

  const workflowSteps = useMemo(
    () =>
      getWorkflowSteps({
        mode,
        intakeStarted,
        isPayloadReady,
        isSubmitting,
        result
      }),
    [mode, intakeStarted, isPayloadReady, isSubmitting, result]
  );

  const resultMetrics = useMemo(() => getResultMetrics(result), [result]);
  const ontologySignal = useMemo(() => getOntologySignal({ mode, form, fhirText }), [mode, form, fhirText]);

  const updateForm = useCallback((partialUpdate) => {
    setForm((previous) => ({ ...previous, ...partialUpdate }));
  }, []);

  const updateOptions = useCallback((partialUpdate) => {
    setOptions((previous) => ({ ...previous, ...partialUpdate }));
  }, []);

  const toggleMatch = useCallback((id) => {
    setExpandedMatchIds((previous) => {
      const next = new Set(previous);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }, []);

  const applyRunResult = useCallback(
    (body) => {
      setResult(body);
      setExpandedMatchIds(new Set());
      setError("");
      if (onRunCompleted) onRunCompleted(body?.run_id || "");
    },
    [onRunCompleted]
  );

  const loadSampleProfile = useCallback(() => {
    setMode("profile");
    setForm(SAMPLE_PROFILE);
    setOptions((previous) => ({ ...previous, useSampleFallback: true }));
  }, []);

  const loadSampleFhir = useCallback(() => {
    setMode("fhir");
    setFhirText(JSON.stringify(SAMPLE_FHIR_BUNDLE, null, 2));
    setOptions((previous) => ({ ...previous, useSampleFallback: true }));
  }, []);

  const runProfileMatch = useCallback(async () => {
    if (!canRun) return;

    setIsSubmitting(true);
    setError("");

    try {
      const payload = buildProfilePayload(form, options);
      const response = await fetch(`${apiBase}/v1/match`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      const body = await response.json();
      if (!response.ok) throw new Error(getErrorMessage(body, "Unable to run matching."));
      applyRunResult(body);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to run matching.");
    } finally {
      setIsSubmitting(false);
    }
  }, [apiBase, applyRunResult, canRun, form, options]);

  const runFhirMatch = useCallback(async () => {
    if (!canRun) return;

    setIsSubmitting(true);
    setError("");

    try {
      const parsedBundle = JSON.parse(fhirText);
      const payload = buildFhirPayload(parsedBundle, options);
      const response = await fetch(`${apiBase}/v1/match/fhir`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      const body = await response.json();
      if (!response.ok) throw new Error(getErrorMessage(body, "Unable to run FHIR matching."));
      applyRunResult(body);
    } catch (err) {
      if (err instanceof SyntaxError) {
        setError("FHIR JSON is invalid. Fix formatting and try again.");
      } else {
        setError(err instanceof Error ? err.message : "Unable to run FHIR matching.");
      }
    } finally {
      setIsSubmitting(false);
    }
  }, [apiBase, applyRunResult, canRun, fhirText, options]);

  const runCurrentMode = useCallback(() => {
    if (mode === "profile") {
      void runProfileMatch();
      return;
    }
    void runFhirMatch();
  }, [mode, runFhirMatch, runProfileMatch]);

  return {
    mode,
    setMode,
    form,
    updateForm,
    options,
    updateOptions,
    fhirText,
    setFhirText,
    isSubmitting,
    error,
    setError,
    result,
    summary,
    expandedMatchIds,
    toggleMatch,
    applyRunResult,
    profileMissing,
    fhirValidation,
    isPayloadReady,
    missingRequirements,
    canRun,
    workflowSteps,
    resultMetrics,
    ontologySignal,
    loadSampleProfile,
    loadSampleFhir,
    runCurrentMode
  };
}
