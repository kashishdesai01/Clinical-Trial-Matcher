import MatchCard from "./MatchCard";
import ResultSkeleton from "./ResultSkeleton";

export default function ResultsPanel({
  result,
  summary,
  resultMetrics,
  mode,
  ontologySignal,
  error,
  isSubmitting,
  expandedMatchIds,
  onToggleMatch,
  onRecordAction
}) {
  return (
    <section className="panel-glass results-panel">
      <div className="section-head">
        <div>
          <p className="kicker">Results</p>
          <h2>Ranked Trials</h2>
        </div>
        {result?.run_id ? <code className="run-id">{result.run_id}</code> : null}
      </div>

      <div className="trust-strip">
        <article className="trust-card">
          <span>Safety Flags</span>
          <strong>{resultMetrics.hardConflicts}</strong>
          <p>Hard exclusion conflicts detected across ranked trials.</p>
        </article>
        <article className="trust-card">
          <span>Evidence Coverage</span>
          <strong>{resultMetrics.evidenceRows}</strong>
          <p>Criterion-level evidence lines evaluated by matching engine.</p>
        </article>
        <article className="trust-card">
          <span>Ontology Signal</span>
          <strong>{mode === "profile" ? "Structured Profile" : "FHIR Structured"}</strong>
          <p>{ontologySignal}</p>
        </article>
        <article className="trust-card">
          <span>Reasoning Trace</span>
          <strong>
            {resultMetrics.traceableTrials}/{resultMetrics.totalTrials || 0} trials
          </strong>
          <p>Parser trace can be inspected per trial in Evidence panel.</p>
        </article>
      </div>

      {summary ? (
        <div className="summary-grid">
          <div className="summary-item">
            <span>Eligible</span>
            <strong>{summary.eligible}</strong>
          </div>
          <div className="summary-item">
            <span>Needs Review</span>
            <strong>{summary.needs_review}</strong>
          </div>
          <div className="summary-item">
            <span>Ineligible</span>
            <strong>{summary.ineligible}</strong>
          </div>
        </div>
      ) : null}

      {error ? <div className="message error">{error}</div> : null}
      {result?.normalisation_warnings?.length ? (
        <div className="message warn">Normalization notes: {result.normalisation_warnings.join(" | ")}</div>
      ) : null}
      {result?.warnings?.length ? <div className="message warn">{result.warnings.join(" | ")}</div> : null}

      {isSubmitting ? (
        <ResultSkeleton />
      ) : !result?.matches?.length ? (
        <div className="empty-state">
          <h3>No ranked trials yet</h3>
          <p>
            Complete required patient fields, validate API connectivity, then run matching. Results will include match score,
            exclusion conflicts, and parser-backed evidence.
          </p>
        </div>
      ) : (
        <div className="result-list">
          {result.matches.map((match, index) => {
            const cardId = `${match.nct_id}-${index}`;
            return (
              <MatchCard
                key={cardId}
                match={match}
                index={index}
                isOpen={expandedMatchIds.has(cardId)}
                onToggle={() => onToggleMatch(cardId)}
                onRecordAction={onRecordAction}
              />
            );
          })}
        </div>
      )}
    </section>
  );
}
