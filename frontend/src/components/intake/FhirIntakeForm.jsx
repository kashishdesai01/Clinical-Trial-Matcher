import FloatingTextArea from "../form/FloatingTextArea";
import IntakeGroup from "./IntakeGroup";

export default function FhirIntakeForm({ fhirText, onFhirChange }) {
  return (
    <div className="group-stack">
      <IntakeGroup
        tone="indigo"
        title="FHIR Bundle"
        description="Paste a valid FHIR Bundle payload. Parser traces will map extracted facts."
      >
        <FloatingTextArea label="FHIR Bundle JSON" value={fhirText} onChange={onFhirChange} rows={16} />
      </IntakeGroup>
    </div>
  );
}
