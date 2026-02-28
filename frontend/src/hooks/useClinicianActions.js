import { useEffect, useMemo, useState } from "react";

export default function useClinicianActions({ apiBase, runId, authHeaders = {} }) {
  const [actionsLoading, setActionsLoading] = useState(false);
  const [actionsError, setActionsError] = useState("");
  const [actions, setActions] = useState([]);
  const [refreshTick, setRefreshTick] = useState(0);

  useEffect(() => {
    let mounted = true;

    async function loadActions() {
      setActionsLoading(true);
      setActionsError("");

      try {
        const query = new URLSearchParams({ limit: "20" });
        if (runId) query.set("run_id", runId);

        const response = await fetch(`${apiBase}/v1/actions?${query.toString()}`, {
          headers: authHeaders
        });
        const body = await response.json();
        if (!mounted) return;

        if (!response.ok) {
          const message = body?.error?.message || "Could not load clinician actions.";
          setActionsError(message);
          setActions([]);
          return;
        }

        setActions(Array.isArray(body) ? body : []);
      } catch {
        if (!mounted) return;
        setActionsError("Could not load clinician actions.");
        setActions([]);
      } finally {
        if (mounted) setActionsLoading(false);
      }
    }

    loadActions();

    return () => {
      mounted = false;
    };
  }, [apiBase, authHeaders, runId, refreshTick]);

  return useMemo(
    () => ({
      actions,
      actionsLoading,
      actionsError,
      refreshActions: () => setRefreshTick((value) => value + 1),
    }),
    [actions, actionsError, actionsLoading]
  );
}
