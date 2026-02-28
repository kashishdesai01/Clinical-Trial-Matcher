export default function NarrativePanel({ activeStep, resultMetrics, nextAction }) {
  return (
    <section className="panel-glass narrative-panel">
      <div className="narrative-copy">
        <p className="kicker">Clinical Decision Support</p>
        <h2>Turn patient context into an explainable trial shortlist.</h2>
        <p>
          Capture structured oncology facts, validate readiness, then generate ranked trials with explicit exclusion conflicts and
          parser-backed reasoning.
        </p>
      </div>
      <div className="narrative-metrics">
        <article className="story-card">
          <span>Current Stage</span>
          <strong>{activeStep?.label || "Intake"}</strong>
          <p>{activeStep?.description || "Collect patient data."}</p>
        </article>
        <article className="story-card">
          <span>Outcome Target</span>
          <strong>{resultMetrics.totalTrials ? `${resultMetrics.totalTrials} ranked trials` : "Actionable shortlist"}</strong>
          <p>{resultMetrics.avgScore !== null ? `Average score ${resultMetrics.avgScore}%` : "Generate high-confidence ranking."}</p>
        </article>
        <article className="story-card">
          <span>Next Best Action</span>
          <strong>Guided Task</strong>
          <p>{nextAction}</p>
        </article>
      </div>
    </section>
  );
}
