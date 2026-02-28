export default function IntakeGroup({ title, description, tone = "neutral", children }) {
  return (
    <section className={`intake-group tone-${tone}`}>
      <header>
        <h3>{title}</h3>
        <p>{description}</p>
      </header>
      <div className="intake-group-body">{children}</div>
    </section>
  );
}
