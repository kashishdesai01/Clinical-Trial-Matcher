export default function ResultSkeleton() {
  return (
    <div className="skeleton-stack">
      {Array.from({ length: 3 }).map((_, idx) => (
        <article className="match-card skeleton" key={idx}>
          <div className="skeleton-line w-30" />
          <div className="skeleton-line w-70" />
          <div className="skeleton-line w-55" />
          <div className="skeleton-line w-90" />
          <div className="skeleton-line w-80" />
        </article>
      ))}
    </div>
  );
}
