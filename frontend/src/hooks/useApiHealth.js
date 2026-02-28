import { useCallback, useEffect, useState } from "react";

/**
 * Tracks API health and exposes a manual probe action.
 * @param {string} apiBase
 */
export default function useApiHealth(apiBase) {
  const [apiHealth, setApiHealth] = useState("checking");

  const probeApiHealth = useCallback(async () => {
    setApiHealth("checking");
    try {
      const response = await fetch(`${apiBase}/health`);
      setApiHealth(response.ok ? "online" : "offline");
    } catch {
      setApiHealth("offline");
    }
  }, [apiBase]);

  useEffect(() => {
    let mounted = true;

    async function initialProbe() {
      try {
        const response = await fetch(`${apiBase}/health`);
        if (!mounted) return;
        setApiHealth(response.ok ? "online" : "offline");
      } catch {
        if (!mounted) return;
        setApiHealth("offline");
      }
    }

    initialProbe();

    return () => {
      mounted = false;
    };
  }, [apiBase]);

  return { apiHealth, probeApiHealth };
}
