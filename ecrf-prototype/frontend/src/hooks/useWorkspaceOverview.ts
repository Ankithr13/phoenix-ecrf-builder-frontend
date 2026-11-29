import { useEffect, useState } from "react";
import { api } from "../api/client";
import { useAuth } from "../auth/useAuth";
import { useProtocols } from "./useProtocols";

export interface WorkspaceCounts {
  studies: number | null;
  protocols: number;
  pending_reviews: number;
  queries_for_me: number | null;
  locked_protocols: number;
  unextracted_protocols: number;
}
export function useWorkspaceOverview() {
  const { me, can } = useAuth();
  const protocols = useProtocols();
  const [attempt, setAttempt] = useState(0);
  const enabled = !me?.must_change_password && (can("query.raise") || can("query.answer") || can("query.close"));
  const key = JSON.stringify([me?.user.id, me?.org.id, me?.role, attempt]);
  const [queries, setQueries] = useState<{ key: string; count: number | null; error: string | null } | null>(null);
  useEffect(() => {
    if (!enabled) return;
    let active = true;
    api.queries().then((rows) => {
      if (active) setQueries({ key, count: rows.filter((row) => row.for_me).length, error: null });
    }).catch(() => {
      if (active) setQueries({ key, count: null, error: "The query count could not be loaded. Refresh to retry." });
    });
    return () => { active = false; };
  }, [key, enabled]);
  const current = enabled && queries?.key === key ? queries : null;
  const counts: WorkspaceCounts = {
    studies: null,
    protocols: protocols.rows.length,
    pending_reviews: protocols.rows.filter((p) => p.latest_version !== null && p.state !== "locked").length,
    queries_for_me: current?.count ?? null,
    locked_protocols: protocols.rows.filter((p) => p.state === "locked" && p.latest_version !== null).length,
    unextracted_protocols: protocols.rows.filter((p) => p.latest_version === null).length,
  };
  return {
    overview: !can("protocol.view") || protocols.loading || protocols.error ? null : { counts },
    refreshing: protocols.loading,
    error: protocols.error ?? current?.error ?? null,
    refresh: () => { protocols.refresh(); setAttempt((previous) => previous + 1); },
  };
}
