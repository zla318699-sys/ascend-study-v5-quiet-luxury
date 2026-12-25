import { queryOptions } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { api, ApiError, ok, type Schemas } from "@/api/client";
import { queries, useAction } from "@/api/query";
import { setNova } from "@/app/nova/store";
import { toast } from "@/ds/toast";

export type Session = Schemas["StudySessionView"];
export type Step = Session["step"];

export const sessionByIdQuery = (session_id: string) =>
  queryOptions({
    queryKey: ["session-run", session_id],
    queryFn: ({ signal }) => ok(api.GET("/api/v1/sessions/{session_id}", { signal, params: { path: { session_id } } })),
    staleTime: Infinity,
  });

/** The six phases a learner sees. The server's twelve steps live inside them. */
export const PHASES = [
  { key: "understand", steps: ["goal", "explain", "model"] },
  { key: "close", steps: ["pause"] },
  { key: "recall", steps: ["recall", "answer"] },
  { key: "fix", steps: ["analysis", "correction", "reteach"] },
  { key: "link", steps: ["connect", "map"] },
  { key: "keep", steps: ["schedule", "done"] },
] as const satisfies readonly { key: string; steps: readonly Step[] }[];

export const phaseOf = (step: Step): number => PHASES.findIndex((phase) => (phase.steps as readonly Step[]).includes(step));

/** Every move goes through the server, which owns the order of the steps. */
export function useSessionMoves(session: Session) {
  const { t } = useTranslation();
  const path = { params: { path: { session_id: session.id } } };
  const store = (next: Session) => queries.setQueryData(sessionByIdQuery(session.id).queryKey, next);
  const failed = (error: Error) => {
    if (!(error instanceof ApiError) || error.code !== "step_mismatch") return toast.error(error);
    toast.note(t("session.moved"));
    void queries.invalidateQueries({ queryKey: ["session-run", session.id] });
  };
  const advance = useAction((reread: boolean) => ok(api.POST("/api/v1/sessions/{session_id}/advance", { ...path, body: { expected_step: session.step, reread } })), {
    quiet: true,
    keep: session.step !== "map" && session.step !== "schedule",
    then: store,
    failed,
  });
  const answer = useAction((body: Schemas["SessionAnswer"]) => ok(api.POST("/api/v1/sessions/{session_id}/answers", { ...path, body })), {
    quiet: true,
    then: (next) => {
      store(next);
      setNova(next.feedback?.result === "correct" ? "success" : "retry");
    },
    failed,
  });
  const pause = useAction(() => ok(api.POST("/api/v1/sessions/{session_id}/pause", path)), { then: store });
  const resume = useAction(() => ok(api.POST("/api/v1/sessions/{session_id}/resume", path)), { then: store });
  const end = useAction(() => ok(api.POST("/api/v1/sessions/{session_id}/abandon", path)));
  return { advance, answer, pause, resume, end };
}

/** Seconds of work so far, counted on the server and carried on here between two answers from it. */
export function useElapsed(session: Session, updatedAt: number): number {
  const [now, setNow] = useState(() => Date.now());
  const running = session.status === "active";
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [running]);
  return session.active_seconds + (running ? Math.max(0, Math.floor((now - updatedAt) / 1000)) : 0);
}
