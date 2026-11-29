import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { ProtocolListItem } from "../api/types";
import { useAuth } from "../auth/useAuth";

export function useProtocols(requested = true) {
  const { me, can } = useAuth();
  const enabled = requested && !me?.must_change_password && can("protocol.view");
  const [attempt, setAttempt] = useState(0);
  const key = JSON.stringify([me?.user.id, me?.org.id, me?.role, enabled, attempt]);
  const [result, setResult] = useState<{ key: string; rows: ProtocolListItem[]; error: string | null } | null>(null);
  useEffect(() => {
    if (!enabled) return;
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    const load = async () => {
      try {
        const rows = await api.listProtocols();
        if (!active) return;
        setResult({ key, rows, error: null });
        if (rows.some((p) => p.job?.status === "queued" || p.job?.status === "running")) timer = setTimeout(load, 3000);
      } catch {
        if (active) setResult({ key, rows: [], error: "Could not load protocols. Retry to see the current workspace." });
      }
    };
    void load();
    return () => { active = false; clearTimeout(timer); };
  }, [key, enabled]);
  const current = result?.key === key ? result : null;
  return { rows: enabled ? current?.rows ?? [] : [], loading: enabled && !current, error: enabled ? current?.error ?? null : null, refresh: () => setAttempt((previous) => previous + 1) };
}
