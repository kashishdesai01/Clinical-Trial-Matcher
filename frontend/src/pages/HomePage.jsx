import { useMemo, useState } from "react";
import HistoryPanel from "../components/history/HistoryPanel";
import IntakePanel from "../components/intake/IntakePanel";
import NarrativePanel from "../components/panels/NarrativePanel";
import ResultsPanel from "../components/results/ResultsPanel";
import SidebarPanel from "../components/sidebar/SidebarPanel";
import useApiHealth from "../hooks/useApiHealth";
import useApiAuth from "../hooks/useApiAuth";
import useClinicianActions from "../hooks/useClinicianActions";
import useMatcher from "../hooks/useMatcher";
import useRunHistory from "../hooks/useRunHistory";
import useAuthzTelemetry from "../hooks/useAuthzTelemetry";
import { getNextAction } from "../utils/matcher";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

export default function HomePage() {
  const { apiHealth, probeApiHealth } = useApiHealth(API_BASE);
  const apiAuth = useApiAuth();
  const [timelineRefreshTick, setTimelineRefreshTick] = useState(0);

  const matcher = useMatcher({
    apiBase: API_BASE,
    apiHealth
  });

  const history = useRunHistory({
    apiBase: API_BASE,
    runTriggerId: matcher.result?.run_id,
    onRunLoaded: matcher.applyRunResult,
    onRunLoadError: matcher.setError
  });

  const actionRunId = history.selectedRunId || matcher.result?.run_id || "";
  const clinicianActions = useClinicianActions({
    apiBase: API_BASE,
    runId: actionRunId,
    authHeaders: apiAuth.authHeaders
  });
  const authzTelemetry = useAuthzTelemetry({
    apiBase: API_BASE,
    authHeaders: apiAuth.authHeaders,
    refreshTick: timelineRefreshTick
  });

  const nextAction = useMemo(
    () =>
      getNextAction({
        apiHealth,
        missingRequirements: matcher.missingRequirements,
        result: matcher.result
      }),
    [apiHealth, matcher.missingRequirements, matcher.result]
  );

  const activeStep =
    matcher.workflowSteps.find((step) => step.state === "active") || matcher.workflowSteps[matcher.workflowSteps.length - 1];

  function refreshTimeline() {
    history.refreshHistory();
    clinicianActions.refreshActions();
    setTimelineRefreshTick((value) => value + 1);
  }

  async function recordClinicianAction(nctId, action) {
    if (!matcher.result?.run_id) return;
    try {
      await fetch(`${API_BASE}/v1/actions`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...apiAuth.authHeaders },
        body: JSON.stringify({
          run_id: matcher.result.run_id,
          nct_id: nctId,
          action,
          metadata: { source: "frontend_match_card" }
        })
      });
      clinicianActions.refreshActions();
    } catch {
      // Action logging is non-blocking for the core matching workflow.
    }
  }

  return (
    <div className={`app-root ${history.hasPersistedHistory && history.historyExpanded ? "history-expanded" : "history-collapsed"}`}>
      <div className="grain" />

      <SidebarPanel
        apiHealth={apiHealth}
        apiBase={API_BASE}
        onRetryApi={probeApiHealth}
        onLoadDemo={matcher.loadSampleProfile}
        workflowSteps={matcher.workflowSteps}
        mode={matcher.mode}
        onModeChange={matcher.setMode}
        options={matcher.options}
        onOptionsChange={matcher.updateOptions}
        onLoadSampleProfile={matcher.loadSampleProfile}
        onLoadSampleFhir={matcher.loadSampleFhir}
        authRole={apiAuth.role}
        authApiKey={apiAuth.apiKey}
        onAuthRoleChange={apiAuth.setRole}
        onAuthApiKeyChange={apiAuth.setApiKey}
        onClearAuth={apiAuth.clearAuth}
      />

      <main className="content">
        <NarrativePanel activeStep={activeStep} resultMetrics={matcher.resultMetrics} nextAction={nextAction} />

        <IntakePanel
          mode={matcher.mode}
          canRun={matcher.canRun}
          apiHealth={apiHealth}
          form={matcher.form}
          onFormChange={matcher.updateForm}
          fhirText={matcher.fhirText}
          onFhirChange={(event) => matcher.setFhirText(event.target.value)}
          missingRequirements={matcher.missingRequirements}
          isSubmitting={matcher.isSubmitting}
          onRun={matcher.runCurrentMode}
        />

        <ResultsPanel
          result={matcher.result}
          summary={matcher.summary}
          resultMetrics={matcher.resultMetrics}
          mode={matcher.mode}
          ontologySignal={matcher.ontologySignal}
          error={matcher.error}
          isSubmitting={matcher.isSubmitting}
          expandedMatchIds={matcher.expandedMatchIds}
          onToggleMatch={matcher.toggleMatch}
          onRecordAction={recordClinicianAction}
        />
      </main>

      <HistoryPanel
        hasPersistedHistory={history.hasPersistedHistory}
        historyExpanded={history.historyExpanded}
        onToggleExpanded={history.toggleHistoryExpanded}
        historyLoading={history.historyLoading}
        historyError={history.historyError}
        runHistory={history.runHistory}
        selectedRunId={history.selectedRunId}
        onOpenRun={history.openRun}
        onRefresh={refreshTimeline}
        nextAction={nextAction}
        result={matcher.result}
        resultMetrics={matcher.resultMetrics}
        canRun={matcher.canRun}
        onRun={matcher.runCurrentMode}
        actions={clinicianActions.actions}
        actionsLoading={clinicianActions.actionsLoading}
        actionsError={clinicianActions.actionsError}
        telemetryLoading={authzTelemetry.telemetryLoading}
        telemetryError={authzTelemetry.telemetryError}
        telemetrySummary={authzTelemetry.telemetrySummary}
      />
    </div>
  );
}
