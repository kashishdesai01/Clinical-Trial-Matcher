import FloatingInput from "../form/FloatingInput";

export default function RunSettingsPanel({ options, onOptionsChange }) {
  return (
    <>
      <div className="setting-grid">
        <FloatingInput
          label="Max Results"
          type="number"
          value={options.maxResults}
          onChange={(event) => onOptionsChange({ maxResults: event.target.value })}
        />
        <FloatingInput
          label="Min Score"
          type="number"
          value={options.minScore}
          onChange={(event) => onOptionsChange({ minScore: event.target.value })}
        />
      </div>

      <label className="toggle">
        <input
          type="checkbox"
          checked={options.includeConflicts}
          onChange={(event) => onOptionsChange({ includeConflicts: event.target.checked })}
        />
        <span>Include conflicts</span>
      </label>

      <label className="toggle">
        <input
          type="checkbox"
          checked={options.includeNotYet}
          onChange={(event) => onOptionsChange({ includeNotYet: event.target.checked })}
        />
        <span>Include not-yet recruiting</span>
      </label>

      <label className="toggle">
        <input
          type="checkbox"
          checked={options.useSampleFallback}
          onChange={(event) => onOptionsChange({ useSampleFallback: event.target.checked })}
        />
        <span>Use sample fallback</span>
      </label>
    </>
  );
}
