import { useEffect, useMemo, useState } from "react";

export default function useAuthzTelemetry({ apiBase, authHeaders = {}, refreshTick = 0 }) {
  const [telemetryLoading, setTelemetryLoading] = useState(false);
  const [telemetryError, setTelemetryError] = useState("");
  const [summary, setSummary] = useState(null);

  useEffect(() => {
    let mounted = true;

    async function loadSummary() {
      setTelemetryLoading(true);
      setTelemetryError("");

      try {
        const response = await fetch(`${apiBase}/v1/authz/denials/summary?limit=5`, {
          headers: authHeaders
        });
        const body = await response.json();
        if (!mounted) return;

        if (!response.ok) {
          const message = body?.error?.message || "Auth telemetry unavailable.";
          setTelemetryError(message);
          setSummary(null);
          return;
        }

        setSummary(body);
      } catch {
        if (!mounted) return;
        setTelemetryError("Auth telemetry unavailable.");
        setSummary(null);
      } finally {
        if (mounted) setTelemetryLoading(false);
      }
    }

    loadSummary();

    return () => {
      mounted = false;
    };
  }, [apiBase, authHeaders, refreshTick]);

  return useMemo(
    () => ({
      telemetryLoading,
      telemetryError,
      telemetrySummary: summary,
    }),
    [summary, telemetryError, telemetryLoading]
  );
}
