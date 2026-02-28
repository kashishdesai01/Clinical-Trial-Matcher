export default function ModeTabs({ mode, onModeChange }) {
  return (
    <div className="tabs">
      <div className="tab-indicator" style={{ transform: mode === "profile" ? "translateX(0%)" : "translateX(100%)" }} />
      <button className={mode === "profile" ? "tab-btn active" : "tab-btn"} onClick={() => onModeChange("profile")} type="button">
        Structured Profile
      </button>
      <button className={mode === "fhir" ? "tab-btn active" : "tab-btn"} onClick={() => onModeChange("fhir")} type="button">
        FHIR Bundle
      </button>
    </div>
  );
}
