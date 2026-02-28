export default function HistoryPanel({
  hasPersistedHistory,
  historyExpanded,
  onToggleExpanded,
  historyLoading,
  historyError,
  runHistory,
  selectedRunId,
  onOpenRun,
  onRefresh,
  nextAction,
  result,
  resultMetrics,
  canRun,
  onRun,
  actions,
  actionsLoading,
  actionsError,
  telemetryLoading,
  telemetryError,
  telemetrySummary
}) {
  return (
    <aside className={`history panel-glass ${hasPersistedHistory && historyExpanded ? "expanded" : "collapsed"}`}>
      <button
        type="button"
        className="history-toggle"
        onClick={onToggleExpanded}
        disabled={!hasPersistedHistory}
        title={hasPersistedHistory ? "Toggle run history" : "History expands after at least one persisted run"}
      >
        {hasPersistedHistory && historyExpanded ? "Collapse" : "Timeline"}
      </button>

      {hasPersistedHistory && historyExpanded ? (
        <>
          <div className="section-head tight">
            <div>
              <p className="kicker">Timeline</p>
              <h2>Run History</h2>
            </div>
            <button type="button" className="btn ghost tiny" onClick={onRefresh}>
              Refresh
            </button>
          </div>

          {historyLoading ? (
            <div className="history-skeleton">
              {Array.from({ length: 6 }).map((_, idx) => (
                <div key={idx} className="skeleton-line w-90" />
              ))}
            </div>
          ) : historyError ? (
            <div className="message warn">{historyError}</div>
          ) : (
            <div className="history-list">
              {runHistory.map((run) => (
                <button
                  key={run.run_id}
                  type="button"
                  className={selectedRunId === run.run_id ? "history-item active" : "history-item"}
                  onClick={() => onOpenRun(run.run_id)}
                >
                  <strong>{run.run_id.slice(0, 12)}...</strong>
                  <span>{new Date(run.processed_at).toLocaleString()}</span>
                  <div className="mini-metrics">
                    <i>E {run.status_summary.eligible}</i>
                    <i>R {run.status_summary.needs_review}</i>
                    <i>I {run.status_summary.ineligible}</i>
                  </div>
                </button>
              ))}
            </div>
          )}

          <div className="action-stream">
            <h3>Recent Actions</h3>
            {actionsLoading ? (
              <p className="action-empty">Loading actions...</p>
            ) : actionsError ? (
              <p className="action-empty">{actionsError}</p>
            ) : !actions.length ? (
              <p className="action-empty">No action events recorded yet.</p>
            ) : (
              <div className="action-list">
                {actions.slice(0, 6).map((item) => (
                  <div key={item.action_id} className="action-item">
                    <strong>{item.action}</strong>
                    <span>{item.nct_id}</span>
                    <i>{new Date(item.recorded_at).toLocaleString()}</i>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="authz-stream">
            <h3>Auth Telemetry</h3>
            {telemetryLoading ? (
              <p className="action-empty">Loading access-denial summary...</p>
            ) : telemetryError ? (
              <p className="action-empty">{telemetryError}</p>
            ) : !telemetrySummary?.total_events ? (
              <p className="action-empty">No denied auth events logged.</p>
            ) : (
              <div className="action-list">
                {telemetrySummary.by_reason.slice(0, 3).map((item) => (
                  <div key={item.key} className="action-item">
                    <strong>{item.key}</strong>
                    <span>{item.count} events</span>
                    <i>reason aggregate</i>
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      ) : (
        <div className="history-mini">
          <p className="kicker">Session Assistant</p>
          <h3>{hasPersistedHistory ? `${runHistory.length} persisted runs` : "Timeline standby"}</h3>
          <p>{nextAction}</p>

          <div className="mini-snapshot">
            <span>Latest run status</span>
            <strong>{result?.run_id ? `${resultMetrics.totalTrials} ranked trials` : "No run submitted"}</strong>
            <p>
              {result?.run_id
                ? `Conflicts ${resultMetrics.hardConflicts} · Unknowns ${resultMetrics.unknowns}`
                : "Submit once to populate timeline and trace audit history."}
            </p>
          </div>

          <div className="guide-actions">
            <button type="button" className="btn ghost tiny" onClick={onRefresh}>
              Refresh Status
            </button>
            <button type="button" className="btn ghost tiny" disabled={!canRun} onClick={onRun}>
              Run Now
            </button>
          </div>

          <div className="mini-actions">
            <span>Action events</span>
            <strong>{actions.length}</strong>
          </div>
        </div>
      )}
    </aside>
  );
}
