import { useQuery } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, CloudCheck, CloudOff, CloudUpload, Eraser, Flag, FlagOff } from "lucide-react";
import { useEffect, useEffectEvent, useRef, useState, useSyncExternalStore } from "react";
import { useTranslation } from "react-i18next";
import { Navigate, useNavigate, useParams } from "react-router";
import { api, ApiError, ok, type Schemas } from "@/api/client";
import { queries, useAction } from "@/api/query";
import { Button } from "@/ds/button";
import { cx } from "@/ds/cx";
import { Dialog } from "@/ds/dialog";
import { Choices } from "@/ds/field";
import { DemoTag, Loaded, Skeleton } from "@/ds/layout";
import { Prose } from "@/ds/mixed";
import { toast } from "@/ds/toast";
import { AnswerInput, firstAnswer } from "@/features/learn/question/AnswerInput";
import { useFormat } from "@/i18n/format";
import { attemptQuery } from "./data";
import { meant, Saver, type Status } from "./saver";

type Attempt = Schemas["AttemptView"];
type Level = "1" | "2" | "3";

export function Component() {
  const { attemptId = "" } = useParams();
  const query = useQuery(attemptQuery(attemptId));
  return (
    <Loaded query={query} skeleton={<div className="mx-auto max-w-3xl px-4 pt-24"><Skeleton className="h-96" /></div>}>
      {(attempt) => (attempt.status === "in_progress" ? <Running attempt={attempt} /> : <Navigate to={`/exams/attempts/${attempt.id}/result`} replace />)}
    </Loaded>
  );
}

/** The server's clock decides. The page only counts down from what the server said was left when it loaded. */
function useLeft(attempt: Attempt): number {
  const [end] = useState(() => performance.now() + attempt.remaining_seconds * 1000);
  const [left, setLeft] = useState(attempt.remaining_seconds);
  useEffect(() => {
    const timer = setInterval(() => setLeft(Math.max(0, Math.ceil((end - performance.now()) / 1000))), 500);
    return () => clearInterval(timer);
  }, [end]);
  return left;
}

function Running({ attempt }: { attempt: Attempt }) {
  const { t } = useTranslation();
  const format = useFormat();
  const navigate = useNavigate();
  const [closed, setClosed] = useState(false);
  const [saver] = useState(
    () =>
      new Saver(
        attempt.items,
        (question_id, body) => ok(api.PUT("/api/v1/exams/attempts/{attempt_id}/answers/{question_id}", { params: { path: { attempt_id: attempt.id, question_id } }, body })),
        (error) => {
          const final = error instanceof ApiError && error.status >= 400 && error.status < 500 && error.status !== 429;
          if (final) setClosed(true);
          return final;
        },
      ),
  );
  const { entries, status } = useSyncExternalStore(saver.subscribe, saver.read);
  const [at, setAt] = useState(0);
  const [asking, setAsking] = useState(false);
  const left = useLeft(attempt);
  const over = left === 0 || closed;
  const total = attempt.items.length;
  const item = attempt.items[at];
  const heading = useRef<HTMLHeadingElement>(null);
  const hand = useAction(
    async () => {
      if (!over) await saver.flush();
      return ok(api.POST("/api/v1/exams/attempts/{attempt_id}/submit", { params: { path: { attempt_id: attempt.id } } }));
    },
    {
      then: (result) => {
        saver.stop();
        queries.setQueryData(["result", attempt.id], result);
        if (result.submitted_by === "deadline") toast.note(t("attempt.over"));
        void navigate(`/exams/attempts/${attempt.id}/result`, { replace: true });
      },
    },
  );
  const finish = useEffectEvent(() => { if (!hand.isPending) hand.mutate(); });
  useEffect(() => { if (over) finish(); }, [over]);
  useEffect(() => {
    const online = () => void saver.flush();
    const leaving = (event: BeforeUnloadEvent) => { if (saver.read().status !== "saved") event.preventDefault(); };
    const hidden = () => { if (document.visibilityState === "hidden") void saver.flush(); };
    addEventListener("online", online);
    addEventListener("beforeunload", leaving);
    document.addEventListener("visibilitychange", hidden);
    return () => {
      removeEventListener("online", online);
      removeEventListener("beforeunload", leaving);
      document.removeEventListener("visibilitychange", hidden);
      saver.stop();
    };
  }, [saver]);
  if (!item) return null;
  const entry = entries[item.question.id];
  const go = (to: number) => {
    setAt(to);
    void saver.flush();
    scrollTo({ top: 0 });
    requestAnimationFrame(() => heading.current?.focus({ preventScroll: true }));
  };
  const stateOf = (id: string) => ({ answered: Boolean(meant(entries[id]?.answer ?? null)), flagged: Boolean(entries[id]?.flagged) });
  const counts = attempt.items.reduce((sum, { question }) => {
    const state = stateOf(question.id);
    return { answered: sum.answered + Number(state.answered), flagged: sum.flagged + Number(state.flagged) };
  }, { answered: 0, flagged: 0 });
  const set = (patch: Parameters<Saver["change"]>[1]) => saver.change(item.question.id, patch);
  const ordering = item.question.payload.kind === "ordering" && !entry?.answer;
  return (
    <div className="min-h-dvh pb-24">
      <title>{`${attempt.title} | ASCEND STUDY`}</title>
      <header className="sticky top-0 z-30 border-b border-line bg-canvas/95">
        <div className="mx-auto flex min-h-16 max-w-6xl flex-wrap items-center gap-x-4 gap-y-1 px-4 py-2">
          <div className="min-w-0 flex-1 basis-40">
            <p className="truncate font-semibold"><bdi>{attempt.title}</bdi></p>
            <Saved status={status} />
          </div>
          <DemoTag show={attempt.synthetic} />
          <Timer left={left} />
          <Button tone="primary" size="sm" busy={hand.isPending} onClick={() => setAsking(true)}>{t("attempt.submit")}</Button>
        </div>
        {left <= 300 && left > 0 ? <p role="alert" className="bg-warn-soft px-4 py-1.5 text-center text-sm font-semibold text-warn">{t("attempt.almost", { time: format.duration(Math.max(1, Math.ceil(left / 60))) })}</p> : null}
      </header>
      <div className="mx-auto grid max-w-6xl gap-8 px-4 pt-7 lg:grid-cols-[minmax(0,1fr)_16rem]">
        <main className="min-w-0">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h1 ref={heading} tabIndex={-1} className="text-2xl font-light outline-none">{t("attempt.question", { number: at + 1, total })}</h1>
            <span className="num text-sm text-muted">{t("attempt.points", { points: format.number(item.points) })}</span>
          </div>
          <div key={item.question.id} className="paper stage mt-4 grid gap-6 rounded-card p-5 sm:p-7">
            <Prose text={item.question.prompt} className="text-xl leading-[1.75]!" />
            <AnswerInput
              question={item.question} value={entry?.answer ?? firstAnswer(item.question.payload)} disabled={over}
              onChange={(answer) => set({ answer })}
            />
            {ordering ? <div><Button size="sm" onClick={() => set({ answer: firstAnswer(item.question.payload) })}>{t("attempt.keepOrder")}</Button></div> : null}
            <div className="flex flex-wrap items-end justify-between gap-4 border-t border-line pt-5">
              <Choices<Level>
                legend={t("question.sure")} value={entry?.confidence ? (String(entry.confidence) as Level) : null} disabled={over}
                options={(["1", "2", "3"] as const).map((level) => ({ value: level, label: t(`common.confidence.${level}`) }))} onChange={(level) => set({ confidence: Number(level) })}
              />
              <div className="flex flex-wrap gap-1">
                <Button tone="plain" size="sm" icon={entry?.flagged ? FlagOff : Flag} aria-pressed={entry?.flagged ?? false} disabled={over} onClick={() => set({ flagged: !entry?.flagged })}>{entry?.flagged ? t("attempt.unflag") : t("attempt.flag")}</Button>
                {meant(entry?.answer ?? null) ? <Button tone="plain" size="sm" icon={Eraser} disabled={over} onClick={() => set({ answer: null })}>{t("attempt.clear")}</Button> : null}
              </div>
            </div>
          </div>
          <div className="mt-5 flex justify-between gap-3">
            <Button icon={ChevronRight} className="ltr:[&>svg]:-scale-x-100" disabled={at === 0} onClick={() => go(at - 1)}>{t("attempt.previous")}</Button>
            {at < total - 1
              ? <Button tone="primary" after={ChevronLeft} className="ltr:[&>svg]:-scale-x-100" onClick={() => go(at + 1)}>{t("attempt.next")}</Button>
              : <Button tone="primary" onClick={() => setAsking(true)}>{t("attempt.submit")}</Button>}
          </div>
        </main>
        <nav aria-label={t("attempt.map")}>
          <h2 className="mb-3 text-sm text-muted">{t("attempt.map")}</h2>
          <ol className="grid grid-cols-6 gap-2 sm:grid-cols-10 lg:sticky lg:top-28 lg:grid-cols-4">
            {attempt.items.map(({ question }, index) => {
              const { answered, flagged } = stateOf(question.id);
              const said = [answered ? t("attempt.state.answered") : t("attempt.state.empty"), flagged ? t("attempt.state.flagged") : ""].filter(Boolean).join("، ");
              return (
                <li key={question.id}>
                  <button
                    type="button" aria-current={index === at ? "step" : undefined} aria-label={`${t("attempt.question", { number: index + 1, total })}. ${said}`} onClick={() => go(index)}
                    className={cx(
                      "num relative grid h-12 w-full place-items-center rounded-t-full rounded-b-xs border-2 pt-1 text-sm font-semibold",
                      answered ? "border-action bg-action text-on-action" : "border-edge/45 bg-raised", index === at && "outline-2 outline-offset-2 outline-accent",
                    )}
                  >
                    {format.number(index + 1)}
                    {flagged ? <Flag aria-hidden className="absolute -end-1 -top-1 size-5 rounded-full bg-accent p-1 text-on-accent" strokeWidth={2.4} /> : null}
                  </button>
                </li>
              );
            })}
          </ol>
        </nav>
      </div>
      <Dialog
        open={asking} onClose={() => setAsking(false)} title={t("attempt.confirm")}
        footer={<><Button onClick={() => setAsking(false)}>{t("attempt.backTo")}</Button><Button tone="primary" busy={hand.isPending} onClick={() => hand.mutate()}>{t("attempt.submit")}</Button></>}
      >
        <dl className="mb-4 grid grid-cols-3 gap-4 text-center">
          {([["answered", counts.answered], ["empty", total - counts.answered], ["flagged", counts.flagged]] as const).map(([key, count]) => (
            <div key={key} className="flex flex-col-reverse"><dt className="text-sm text-muted">{t(`attempt.${key}`)}</dt><dd className="num text-3xl font-light">{format.number(count)}</dd></div>
          ))}
        </dl>
        <p className="text-muted">{t("attempt.confirmBody")}</p>
      </Dialog>
    </div>
  );
}

function Timer({ left }: { left: number }) {
  const { t } = useTranslation();
  const format = useFormat();
  const hours = Math.floor(left / 3600);
  const pad = (value: number) => String(value).padStart(2, "0");
  const shown = `${hours ? `${hours}:` : ""}${hours ? pad(Math.floor((left % 3600) / 60)) : Math.floor(left / 60)}:${pad(left % 60)}`;
  return (
    <span role="timer" aria-label={`${t("attempt.time")}: ${format.duration(Math.ceil(left / 60))}`} className={cx("num text-2xl font-light", left <= 300 && "text-bad")}>
      <bdi dir="ltr">{format.text(shown)}</bdi>
    </span>
  );
}

function Saved({ status }: { status: Status }) {
  const { t } = useTranslation();
  const [Icon, tone] = status === "saved" ? ([CloudCheck, "text-muted"] as const) : status === "saving" ? ([CloudUpload, "text-muted"] as const) : ([CloudOff, "text-bad"] as const);
  return <p role="status" className={cx("flex items-center gap-1.5 text-xs", tone)}><Icon aria-hidden className="size-4" strokeWidth={1.75} />{t(`attempt.${status}`)}</p>;
}
