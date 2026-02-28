import FloatingInput from "../form/FloatingInput";
import FloatingSelect from "../form/FloatingSelect";

const ROLE_OPTIONS = [
  { value: "", label: "No role header" },
  { value: "physician", label: "Physician" },
  { value: "crc", label: "Clinical Research Coordinator" },
  { value: "admin", label: "Admin" },
  { value: "read_only", label: "Read only" },
];

export default function AuthSettingsPanel({ role, apiKey, onRoleChange, onApiKeyChange, onClear }) {
  return (
    <div className="auth-settings">
      <FloatingSelect label="User Role Header" value={role} onChange={(event) => onRoleChange(event.target.value)} options={ROLE_OPTIONS} />
      <FloatingInput
        label="API Key Header"
        type="password"
        value={apiKey}
        onChange={(event) => onApiKeyChange(event.target.value)}
        placeholder="Optional; used for protected endpoints"
      />
      <div className="auth-settings-footer">
        <p>Applied to protected calls such as actions, feedback, and auth telemetry endpoints.</p>
        <button type="button" className="btn ghost tiny" onClick={onClear}>
          Clear
        </button>
      </div>
    </div>
  );
}
