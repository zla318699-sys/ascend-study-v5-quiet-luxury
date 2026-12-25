import { useQuery } from "@tanstack/react-query";
import { X } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { api, ApiError, ok, type Schemas } from "@/api/client";
import { memoryQuery } from "@/api/queries";
import { useAction } from "@/api/query";
import { setNova } from "@/app/nova/store";
import { Button, ButtonLink, buttonClass, Go } from "@/ds/button";
import { Empty, ErrorState, Loaded, Panel, Skeleton } from "@/ds/layout";
import { Meter } from "@/ds/mastery";
import { Reasons } from "@/ds/reasons";
import { AnswerForm, QuestionHead, type Sent } from "@/features/learn/question/AnswerForm";
import { Correction, Parts, Verdict } from "@/features/learn/question/Feedback";
import { MistakeDna } from "@/features/learn/question/MistakeDna";
import { useFormat, useTitle } from "@/i18n/format";
import { reviewQuery } from "./data";

type Item = Schemas["ReviewItemView"];
type Outcome = Schemas["ReviewOutcome"];

export function Component() {
  const query = useQuery({ ...memoryQuery, staleTime: 0 });
  return (
    <Loaded query={query} skeleton={<div className="mx-auto max-w-2xl px-4 pt-24"><Skeleton className="h-96" /></div>}>
      {({ due }) => <Round queue={due} />}
    </Loaded>
  );
}

/** The queue is fixed when the round begins, so that answering a card does not reshuffle the ones that follow. */
function Round({ queue: start }: { queue: Item[] }) {
  const { t } = useTranslation();
  const [queue] = useState(start);
  const [at, setAt] = useState(0);
  const [tally, setTally] = useState({ done: 0, right: 0 });
  const item = queue[at];
  const total = queue.length;
  return (
    <div className="min-h-dvh">
      <title>{`${t("review.title")} | ASCEND STUDY`}</title>
      <header className="sticky top-0 z-30 border-b border-line bg-canvas/95">
        <div className="mx-auto flex min-h-16 max-w-3xl items-center gap-4 px-4">
          <Go to="/memory" aria-label={t("review.exit")} title={t("review.left")} className="tap grid place-items-center rounded-control text-muted hover:bg-action-soft hover:text-text"><X aria-hidden className="size-5" strokeWidth={1.75} /></Go>
          <h1 className="font-semibold">{t("review.title")}</h1>
          <Meter className="flex-1" tone="accent" value={at} max={Math.max(1, total)} label={t("review.title")} show={t("review.progress", { done: at, total })} />
          <span className="num text-sm text-muted">{t("review.progress", { done: Math.min(at + 1, total), total })}</span>
        </div>
      </header>
      <div className="mx-auto max-w-3xl px-4 pt-8 pb-24">
        {!total ? (
          <Empty title={t("review.nothing")} body={t("review.nothingBody")} action={<><ButtonLink tone="primary" to="/practice">{t("practice.title")}</ButtonLink><ButtonLink to="/memory">{t("review.back")}</ButtonLink></>} />
        ) : item ? (
          <Card
            key={item.id} item={item} last={at === total - 1}
            onAnswer={(outcome) => setTally({ done: tally.done + 1, right: tally.right + Number(outcome.feedback.result === "correct") })}
            onNext={() => { setAt(at + 1); scrollTo({ top: 0 }); }}
          />
        ) : <Finished {...tally} />}
      </div>
    </div>
  );
}

function Card({ item, last, onAnswer, onNext }: { item: Item; last: boolean; onAnswer: (outcome: Outcome) => void; onNext: () => void }) {
  const { t } = useTranslation();
  const title = useTitle();
  const query = useQuery(reviewQuery(item.id));
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const question = query.data?.question;
  const answer = useAction(
    (sent: Sent) => ok(api.POST("/api/v1/memory/reviews/{item_id}/answers", { params: { path: { item_id: item.id } }, body: { ...sent, question_id: question?.id ?? "" } })),
    {
      keep: true, // the queue must not move under the learner; leaving the round refreshes everything
      then: (result) => {
        setOutcome(result);
        onAnswer(result);
        setNova(result.feedback.result === "correct" ? "success" : "retry");
      },
    },
  );
  const next = <Button tone="primary" size="lg" onClick={onNext}>{last ? t("review.finish") : t("review.next")}</Button>;
  if (query.error instanceof ApiError && query.error.code === "not_enough_questions")
    return <Empty title={t("review.cannot")} body={t("review.cannotBody")} action={<Button onClick={onNext}>{t("review.skip")}</Button>} />;
  if (query.error) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  if (!question) return <Skeleton className="h-96" />;
  if (!outcome)
    return (
      <Panel>
        <p className="mb-4 text-sm text-muted">{title(item.concept.title)}</p>
        <AnswerForm question={question} busy={answer.isPending} onSend={(sent) => answer.mutate(sent)} />
      </Panel>
    );
  return (
    <div className="stage grid gap-7">
      <QuestionHead question={question} />
      <Verdict feedback={outcome.feedback} />
      {outcome.next ? <Next title={title(item.concept.title)} next={outcome.next} /> : null}
      <Parts question={question} parts={outcome.feedback.parts} />
      <Correction question={question} feedback={outcome.feedback} />
      {outcome.mistake ? <div className="rounded-card border border-line bg-sunken p-5 sm:p-6"><MistakeDna mistake={outcome.mistake} inSession /></div> : null}
      <div>{next}</div>
    </div>
  );
}

function Next({ title, next }: { title: string; next: Schemas["NextReview"] }) {
  const { t } = useTranslation();
  const format = useFormat();
  return (
    <section className="border-s-3 border-accent ps-4">
      <h2 className="text-sm text-muted">{t("review.result", { title })}</h2>
      <p className="text-lg font-semibold">{t("review.when", { when: format.relative(next.due_on), days: t("common.unit.days", { count: next.interval_days }) })}</p>
      <Reasons reasons={next.reasons} open className="mt-1" />
    </section>
  );
}

function Finished({ done, right }: { done: number; right: number }) {
  const { t } = useTranslation();
  return (
    <div className="stage grid justify-items-center gap-3 py-14 text-center">
      <span aria-hidden className="lit grid h-28 w-20 place-items-end rounded-t-full rounded-b-xs border-2 border-accent bg-accent-soft"><span className="mb-3 size-10 justify-self-center rounded-full bg-accent" /></span>
      <h2 className="mt-4 text-3xl">{t("review.done")}</h2>
      <p className="text-muted">{t("review.doneBody", { count: done })} {done ? t("review.right", { right, done }) : null}</p>
      <div className="mt-4 flex flex-wrap justify-center gap-3">
        {/* A plain link: leaving the round reloads what the answers changed. */}
        <a href="/" className={buttonClass({ tone: "primary" })}>{t("session.done.home")}</a>
        <a href="/memory" className={buttonClass({})}>{t("review.back")}</a>
      </div>
    </div>
  );
}
