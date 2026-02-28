import { useState } from "react";
import ScoreDial from "./ScoreDial";
import StatusPill from "./StatusPill";

export default function MatchCard({ match, index, isOpen, onToggle, onRecordAction }) {
  const cardId = `${match.nct_id}-${index}`;
  const hardConflicts = match.criteria_evidence.filter((item) => item.hard_exclusion && item.result === "not_met");
  const [actionStatus, setActionStatus] = useState("");

  async function handleAction(action) {
    if (!onRecordAction) return;
    setActionStatus("Saving...");
    try {
      await onRecordAction(match.nct_id, action);
      setActionStatus(`Action logged: ${action}`);
    } catch {
      setActionStatus("Could not log action.");
    }
  }

  return (
    <article className="match-card" key={cardId} style={{ animationDelay: `${index * 60}ms` }}>
      <div className="match-head">
        <div>
          <p className="nct-id">{match.nct_id}</p>
          <h3>{match.title}</h3>
          <div className="chips">
            <StatusPill status={match.eligibility_status} />
            <span className="pill neutral">{match.phase}</span>
            <span className="pill neutral">{match.status}</span>
          </div>
        </div>
        <ScoreDial score={match.match_score} />
      </div>

      <p className="explanation">{match.explanation}</p>

      {match.score_breakdown ? (
        <div className="score-breakdown-grid">
          <div className="score-breakdown-item">
            <span>Diagnosis</span>
            <strong>{Math.round(match.score_breakdown.diagnosis_condition_match * 100)}%</strong>
          </div>
          <div className="score-breakdown-item">
            <span>Eligibility</span>
            <strong>{Math.round(match.score_breakdown.eligibility_criteria_coverage * 100)}%</strong>
          </div>
          <div className="score-breakdown-item">
            <span>Biomarker</span>
            <strong>{Math.round(match.score_breakdown.biomarker_genomic_match * 100)}%</strong>
          </div>
          <div className="score-breakdown-item">
            <span>Treatment</span>
            <strong>{Math.round(match.score_breakdown.phase_treatment_alignment * 100)}%</strong>
          </div>
          <div className="score-breakdown-item">
            <span>Geo Fit</span>
            <strong>{Math.round(match.score_breakdown.geographic_logistical_fit * 100)}%</strong>
          </div>
          <div className="score-breakdown-item">
            <span>Confidence</span>
            <strong>{match.score_breakdown.confidence_label.replaceAll("_", " ")}</strong>
          </div>
        </div>
      ) : null}

      {hardConflicts.length ? (
        <div className="callout danger">
          <strong>Exclusion conflicts:</strong> {hardConflicts.map((item) => item.trial_text).join(" | ")}
        </div>
      ) : null}

      {match.unknown_requirements?.length ? (
        <div className="callout warning">
          <strong>Needs additional data:</strong> {match.unknown_requirements.join(" | ")}
        </div>
      ) : null}

      <div className="card-actions">
        <button type="button" className="mini-action-btn" onClick={() => handleAction("viewed")}>
          Mark Viewed
        </button>
        <button type="button" className="mini-action-btn" onClick={() => handleAction("bookmarked")}>
          Bookmark
        </button>
        <button type="button" className="mini-action-btn" onClick={() => handleAction("actioned")}>
          Action
        </button>
        <button type="button" className="mini-action-btn danger" onClick={() => handleAction("dismissed")}>
          Dismiss
        </button>
      </div>
      {actionStatus ? <p className="action-status-note">{actionStatus}</p> : null}

      <button className="accordion-trigger" onClick={onToggle} type="button">
        <span>Evidence & parser trace</span>
        <span className={isOpen ? "chevron open" : "chevron"}>▾</span>
      </button>

      <div className={isOpen ? "accordion open" : "accordion"}>
        <div className="accordion-inner">
          <div className="table-wrap">
            <h4>Parsed Criteria</h4>
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Type</th>
                  <th>Operator</th>
                  <th>Entity</th>
                </tr>
              </thead>
              <tbody>
                {match.parsed_criteria?.slice(0, 20).map((item) => (
                  <tr key={item.parsed_criterion_id}>
                    <td>{item.parsed_criterion_id}</td>
                    <td>{item.criterion_type}</td>
                    <td>{item.operator || "-"}</td>
                    <td>{item.entity || "-"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="table-wrap">
            <h4>Criterion Evidence</h4>
            <table>
              <thead>
                <tr>
                  <th>Criterion</th>
                  <th>Patient</th>
                  <th>Result</th>
                  <th>Trace</th>
                </tr>
              </thead>
              <tbody>
                {match.criteria_evidence?.slice(0, 24).map((item) => (
                  <tr key={item.criterion_id}>
                    <td>{item.trial_text}</td>
                    <td>{item.patient_value}</td>
                    <td>{item.result}</td>
                    <td>{item.parsed_criterion_id || "-"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </article>
  );
}
