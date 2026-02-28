export default function ApiStatusCard({ apiHealth, apiBase, onRetry, onLoadDemo }) {
  const statusClass = apiHealth === "online" ? "online" : apiHealth === "checking" ? "checking" : "offline";
  const statusText = apiHealth === "online" ? "API Online" : apiHealth === "checking" ? "Checking API" : "API Offline";

  return (
    <>
      <div className="api-chip">
        <span className={`status-dot ${statusClass}`} />
        <span>{statusText}</span>
        <code>{apiBase}</code>
        <button type="button" className="chip-action" onClick={onRetry}>
          Retry
        </button>
      </div>

      {apiHealth !== "online" ? (
        <div className="offline-guide">
          <p className="guide-title">Connectivity Assistant</p>
          <p>Start services, then retry health check.</p>
          <code>docker compose up --build</code>
          <div className="guide-actions">
            <button type="button" className="btn ghost tiny" onClick={onLoadDemo}>
              Load Demo Intake
            </button>
            <button type="button" className="btn ghost tiny" onClick={onRetry}>
              Re-check API
            </button>
          </div>
        </div>
      ) : null}
    </>
  );
}
