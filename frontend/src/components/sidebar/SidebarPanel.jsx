import BrandHeader from "./BrandHeader";
import ApiStatusCard from "./ApiStatusCard";
import WorkflowRail from "../workflow/WorkflowRail";
import ModeTabs from "./ModeTabs";
import RunSettingsPanel from "./RunSettingsPanel";
import SampleActions from "./SampleActions";
import AuthSettingsPanel from "./AuthSettingsPanel";

export default function SidebarPanel({
  apiHealth,
  apiBase,
  onRetryApi,
  onLoadDemo,
  workflowSteps,
  mode,
  onModeChange,
  options,
  onOptionsChange,
  onLoadSampleProfile,
  onLoadSampleFhir,
  authRole,
  authApiKey,
  onAuthRoleChange,
  onAuthApiKeyChange,
  onClearAuth
}) {
  return (
    <aside className="sidebar panel-glass">
      <BrandHeader />

      <ApiStatusCard apiHealth={apiHealth} apiBase={apiBase} onRetry={onRetryApi} onLoadDemo={onLoadDemo} />

      <div className="sidebar-section">
        <h2>Workflow</h2>
        <WorkflowRail steps={workflowSteps} />
      </div>

      <div className="sidebar-section">
        <h2>Input Mode</h2>
        <ModeTabs mode={mode} onModeChange={onModeChange} />
      </div>

      <div className="sidebar-section">
        <h2>Run Settings</h2>
        <RunSettingsPanel options={options} onOptionsChange={onOptionsChange} />
      </div>

      <div className="sidebar-section">
        <h2>Access Context</h2>
        <AuthSettingsPanel
          role={authRole}
          apiKey={authApiKey}
          onRoleChange={onAuthRoleChange}
          onApiKeyChange={onAuthApiKeyChange}
          onClear={onClearAuth}
        />
      </div>

      <div className="sidebar-section">
        <SampleActions onLoadSampleProfile={onLoadSampleProfile} onLoadSampleFhir={onLoadSampleFhir} />
      </div>
    </aside>
  );
}
