export default function RunBar({ missingRequirements, apiHealth, canRun, isSubmitting, onRun }) {
  return (
    <div className="run-bar">
      <div>
        <p className="run-bar-title">Submission Readiness</p>
        {missingRequirements.length ? (
          <p className="run-hint">Missing or invalid: {missingRequirements.join(" | ")}</p>
        ) : apiHealth !== "online" ? (
          <p className="run-hint">API is offline. Retry connection before submitting.</p>
        ) : (
          <p className="run-hint success">Validated input and API connection detected.</p>
        )}
      </div>
      <button className="btn primary run-btn" disabled={!canRun} onClick={onRun} type="button">
        {isSubmitting ? (
          <span className="btn-loading">
            <span className="spinner" />
            Matching...
          </span>
        ) : (
          "Run Matching Now"
        )}
      </button>
    </div>
  );
}
