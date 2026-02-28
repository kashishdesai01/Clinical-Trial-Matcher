import { useCallback, useEffect, useMemo, useState } from "react";
import { getErrorMessage } from "../utils/matcher";

/**
 * Loads persisted run history and run details.
 * @param {{
 *  apiBase: string,
 *  runTriggerId?: string,
 *  onRunLoaded: (payload: any) => void,
 *  onRunLoadError?: (message: string) => void
 * }} config
 */
export default function useRunHistory({ apiBase, runTriggerId, onRunLoaded, onRunLoadError }) {
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState("");
  const [runHistory, setRunHistory] = useState([]);
  const [selectedRunId, setSelectedRunId] = useState("");
  const [historyExpanded, setHistoryExpanded] = useState(false);
  const [refreshTick, setRefreshTick] = useState(0);

  const hasPersistedHistory = runHistory.length > 0;

  useEffect(() => {
    if (runTriggerId) {
      setSelectedRunId(runTriggerId);
    }
  }, [runTriggerId]);

  useEffect(() => {
    if (hasPersistedHistory) {
      setHistoryExpanded(true);
    }
  }, [hasPersistedHistory]);

  const refreshHistory = useCallback(() => {
    setRefreshTick((previous) => previous + 1);
  }, []);

  const toggleHistoryExpanded = useCallback(() => {
    setHistoryExpanded((previous) => !previous);
  }, []);

  const openRun = useCallback(
    async (runId) => {
      setSelectedRunId(runId);

      try {
        const response = await fetch(`${apiBase}/v1/runs/${runId}`);
        const body = await response.json();
        if (!response.ok) throw new Error(getErrorMessage(body, "Could not load run detail."));
        onRunLoaded(body);
      } catch (err) {
        const message = err instanceof Error ? err.message : "Could not load run detail.";
        if (onRunLoadError) onRunLoadError(message);
      }
    },
    [apiBase, onRunLoaded, onRunLoadError]
  );

  useEffect(() => {
    let mounted = true;

    async function loadHistory() {
      setHistoryLoading(true);
      setHistoryError("");
      try {
        const response = await fetch(`${apiBase}/v1/runs?limit=20&offset=0`);
        const payload = await response.json();
        if (!mounted) return;

        if (!response.ok) {
          setHistoryError(getErrorMessage(payload, "Run history unavailable."));
          return;
        }

        setRunHistory(payload);
      } catch {
        if (!mounted) return;
        setHistoryError("Could not connect to run history endpoint.");
      } finally {
        if (mounted) setHistoryLoading(false);
      }
    }

    loadHistory();

    return () => {
      mounted = false;
    };
  }, [apiBase, runTriggerId, refreshTick]);

  return useMemo(
    () => ({
      historyLoading,
      historyError,
      runHistory,
      selectedRunId,
      historyExpanded,
      hasPersistedHistory,
      refreshHistory,
      toggleHistoryExpanded,
      openRun
    }),
    [
      hasPersistedHistory,
      historyError,
      historyExpanded,
      historyLoading,
      openRun,
      refreshHistory,
      runHistory,
      selectedRunId,
      toggleHistoryExpanded
    ]
  );
}
