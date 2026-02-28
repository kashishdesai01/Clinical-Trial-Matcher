import { useEffect, useMemo, useState } from "react";

const ROLE_STORAGE_KEY = "ctm-auth-role";
const API_KEY_STORAGE_KEY = "ctm-api-key";

function readStorage(key, fallback = "") {
  if (typeof window === "undefined") return fallback;
  try {
    return window.localStorage.getItem(key) || fallback;
  } catch {
    return fallback;
  }
}

export default function useApiAuth() {
  const [role, setRole] = useState(() => readStorage(ROLE_STORAGE_KEY, ""));
  const [apiKey, setApiKey] = useState(() => readStorage(API_KEY_STORAGE_KEY, ""));

  useEffect(() => {
    if (typeof window === "undefined") return;
    try {
      if (role) window.localStorage.setItem(ROLE_STORAGE_KEY, role);
      else window.localStorage.removeItem(ROLE_STORAGE_KEY);
    } catch {
      // Storage failures should not block matching UI behavior.
    }
  }, [role]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    try {
      if (apiKey) window.localStorage.setItem(API_KEY_STORAGE_KEY, apiKey);
      else window.localStorage.removeItem(API_KEY_STORAGE_KEY);
    } catch {
      // Storage failures should not block matching UI behavior.
    }
  }, [apiKey]);

  const authHeaders = useMemo(() => {
    const headers = {};
    if (role) headers["x-user-role"] = role;
    if (apiKey) headers["x-api-key"] = apiKey;
    return headers;
  }, [apiKey, role]);

  return {
    role,
    setRole,
    apiKey,
    setApiKey,
    authHeaders,
    clearAuth: () => {
      setRole("");
      setApiKey("");
    },
  };
}
