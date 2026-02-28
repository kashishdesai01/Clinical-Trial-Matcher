export default function WorkflowRail({ steps }) {
  return (
    <ol className="workflow-rail" aria-label="Matching workflow">
      {steps.map((step) => (
        <li key={step.id} className={`workflow-step ${step.state}`}>
          <span className="step-dot" aria-hidden="true" />
          <div>
            <strong>{step.label}</strong>
            <p>{step.description}</p>
          </div>
        </li>
      ))}
    </ol>
  );
}
