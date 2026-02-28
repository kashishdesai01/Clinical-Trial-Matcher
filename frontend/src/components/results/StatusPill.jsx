export default function StatusPill({ status }) {
  const normalized = String(status || "").toLowerCase();
  const className = normalized.includes("eligible")
    ? "pill eligible"
    : normalized.includes("review")
      ? "pill review"
      : "pill conflict";

  return <span className={className}>{status}</span>;
}
