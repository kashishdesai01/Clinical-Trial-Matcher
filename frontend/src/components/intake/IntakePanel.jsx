import FhirIntakeForm from "./FhirIntakeForm";
import ProfileIntakeForm from "./ProfileIntakeForm";
import RunBar from "../panels/RunBar";

export default function IntakePanel({
  mode,
  canRun,
  apiHealth,
  form,
  onFormChange,
  fhirText,
  onFhirChange,
  missingRequirements,
  isSubmitting,
  onRun
}) {
  return (
    <section className="panel-glass input-panel">
      <div className="section-head">
        <div>
          <p className="kicker">Patient Intake</p>
          <h2>{mode === "profile" ? "Structured Clinical Profile" : "FHIR Bundle Submission"}</h2>
        </div>
        <span className={canRun ? "readiness-chip ready" : "readiness-chip blocked"}>
          {canRun ? "Ready to Run" : apiHealth !== "online" ? "API Required" : "Needs Validation"}
        </span>
      </div>

      {mode === "profile" ? (
        <ProfileIntakeForm form={form} onFormChange={onFormChange} />
      ) : (
        <FhirIntakeForm fhirText={fhirText} onFhirChange={onFhirChange} />
      )}

      <RunBar
        missingRequirements={missingRequirements}
        apiHealth={apiHealth}
        canRun={canRun}
        isSubmitting={isSubmitting}
        onRun={onRun}
      />
    </section>
  );
}
