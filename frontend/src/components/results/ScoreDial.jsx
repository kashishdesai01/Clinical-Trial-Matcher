export default function ScoreDial({ score }) {
  const pct = Math.round((score || 0) * 100);

  return (
    <div className="score-dial" style={{ "--pct": `${pct}%` }}>
      <div className="score-dial-inner">
        <strong>{pct}%</strong>
      </div>
    </div>
  );
}
