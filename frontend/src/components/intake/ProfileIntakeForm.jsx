import FloatingInput from "../form/FloatingInput";
import FloatingSelect from "../form/FloatingSelect";
import IntakeGroup from "./IntakeGroup";

export default function ProfileIntakeForm({ form, onFormChange }) {
  return (
    <div className="group-stack">
      <IntakeGroup tone="cyan" title="Identity & Demographics" description="Basic patient context used for eligibility filters.">
        <div className="grid-3">
          <FloatingInput
            label="Patient Hash"
            value={form.patientIdHash}
            onChange={(event) => onFormChange({ patientIdHash: event.target.value })}
          />
          <FloatingInput
            label="Age"
            type="number"
            value={form.age}
            onChange={(event) => onFormChange({ age: event.target.value })}
          />
          <FloatingSelect
            label="Sex"
            value={form.sex}
            onChange={(event) => onFormChange({ sex: event.target.value })}
            options={[
              { value: "F", label: "Female" },
              { value: "M", label: "Male" },
              { value: "O", label: "Other" }
            ]}
          />
        </div>
      </IntakeGroup>

      <IntakeGroup tone="violet" title="Diagnosis & Stage" description="Clinical diagnosis coding and disease state.">
        <FloatingInput
          label="Diagnosis Text"
          value={form.diagnosisText}
          onChange={(event) => onFormChange({ diagnosisText: event.target.value })}
        />
        <div className="grid-3">
          <FloatingInput
            label="ICD Code"
            value={form.diagnosisCode}
            onChange={(event) => onFormChange({ diagnosisCode: event.target.value })}
          />
          <FloatingInput label="Stage" value={form.stage} onChange={(event) => onFormChange({ stage: event.target.value })} />
          <FloatingInput label="ECOG" value={form.ecog} onChange={(event) => onFormChange({ ecog: event.target.value })} />
        </div>
      </IntakeGroup>

      <IntakeGroup
        tone="amber"
        title="Molecular & Treatment Context"
        description="Signals that commonly drive trial inclusion or exclusion criteria."
      >
        <FloatingInput
          label="Biomarkers (GENE:VARIANT:STATUS)"
          value={form.biomarkersText}
          onChange={(event) => onFormChange({ biomarkersText: event.target.value })}
        />
        <FloatingInput
          label="Therapies (comma separated)"
          value={form.therapiesText}
          onChange={(event) => onFormChange({ therapiesText: event.target.value })}
        />
        <FloatingInput
          label="Labs (Name|Value|Unit)"
          value={form.labsText}
          onChange={(event) => onFormChange({ labsText: event.target.value })}
        />
        <FloatingInput
          label="Comorbidities"
          value={form.comorbiditiesText}
          onChange={(event) => onFormChange({ comorbiditiesText: event.target.value })}
        />
      </IntakeGroup>
    </div>
  );
}
