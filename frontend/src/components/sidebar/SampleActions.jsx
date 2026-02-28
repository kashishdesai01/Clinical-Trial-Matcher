export default function SampleActions({ onLoadSampleProfile, onLoadSampleFhir }) {
  return (
    <div className="actions">
      <button type="button" className="btn ghost" onClick={onLoadSampleProfile}>
        Sample Profile
      </button>
      <button type="button" className="btn ghost" onClick={onLoadSampleFhir}>
        Sample FHIR
      </button>
    </div>
  );
}
