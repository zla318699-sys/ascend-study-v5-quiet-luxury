import { useQuery } from "@tanstack/react-query";
import { Check } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { api, ok, type Schemas } from "@/api/client";
import { cortexQuery, homeQuery, universeQuery } from "@/api/queries";
import { queries, useAction } from "@/api/query";
import { nextPath } from "@/app/paths";
import { mindmapQuery, scheduleQuery } from "@/features/memory/data";
import { Niche } from "@/features/home/Arcade";
import { NextTitle } from "@/features/home/next";
import { Button, ButtonLink } from "@/ds/button";
import { cx } from "@/ds/cx";
import { Field, Input, Select } from "@/ds/field";
import { DemoTag, Skeleton } from "@/ds/layout";
import { Lamp } from "@/ds/mastery";
import { Mixed, Prose } from "@/ds/mixed";
import { Reasons } from "@/ds/reasons";
import { useFormat, useTitle } from "@/i18n/format";
import { Figure } from "../figure/Figure";
import { AnswerForm, QuestionHead } from "../question/AnswerForm";
import { Correction, Parts, SourceLink, Verdict } from "../question/Feedback";
import { MistakeDna } from "../question/MistakeDna";
import type { Session, useSessionMoves } from "./data";

type Moves = ReturnType<typeof useSessionMoves>;
interface StepProps {
  session: Session;
  moves: Moves;
}

function Stage({ title, lead, children, action, wide }: { title: string; lead?: ReactNode; children?: ReactNode; action?: ReactNode; wide?: boolean }) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    heading.current?.focus({ preventScroll: true });
    scrollTo({ top: 0 });
  }, []);
  return (
    <section className={cx("stage w-full pb-28 lg:pb-12", wide ? "max-w-5xl" : "mx-auto max-w-2xl xl:mx-0")}>
      <h1 ref={heading} tabIndex={-1} className="text-3xl outline-none">{title}</h1>
      {lead ? <p className="mt-2 max-w-[60ch] text-muted">{lead}</p> : null}
      {children ? <div className="mt-7 grid gap-7">{children}</div> : null}
      {action ? (
        <div className="fixed inset-x-0 bottom-0 z-30 flex flex-wrap gap-3 border-t border-line bg-canvas/95 px-4 pt-3 pb-[calc(0.75rem+env(safe-area-inset-bottom))] lg:static lg:mt-9 lg:border-0 lg:bg-transparent lg:p-0">
          {action}
        </div>
      ) : null}
    </section>
  );
}

function Go({ moves, children, reread = false }: { moves: Moves; children: ReactNode; reread?: boolean }) {
  const { isPending, variables, mutate } = moves.advance;
  return (
    <Button tone={reread ? "quiet" : "primary"} size="lg" className={reread ? undefined : "flex-1 lg:flex-none"} busy={isPending && variables === reread} disabled={isPending} onClick={() => mutate(reread)}>
      {children}
    </Button>
  );
}

/** Steps whose picture needs the whole width. */
export const isWide = (session: Session): boolean => Boolean(session.visual) && (session.step === "model" || session.step === "reteach");

export function StepView({ session, moves }: StepProps) {
  switch (session.step) {
    case "goal": return <Goal session={session} moves={moves} />;
    case "explain": return <Explain session={session} moves={moves} />;
    case "model": return <Model session={session} moves={moves} />;
    case "pause": return <Breath session={session} moves={moves} />;
    case "recall": return <Recall session={session} moves={moves} />;
    case "answer": return <Answering session={session} moves={moves} />;
    case "analysis": return <Analysis session={session} moves={moves} />;
    case "correction": return <Correcting session={session} moves={moves} />;
    case "reteach": return <Reteach session={session} moves={moves} />;
    case "connect": return <Connect session={session} moves={moves} />;
    case "map": return <Place session={session} moves={moves} />;
    case "schedule": return <Return session={session} moves={moves} />;
    case "done": return <Done session={session} />;
  }
}

function Goal({ session, moves }: StepProps) {
  const { t } = useTranslation();
  const title = useTitle();
  const { rules } = session;
  const lines = [
    t("session.goal.questions", { questions: t("common.unit.questions", { count: rules.questions }) }),
    rules.hints ? t("session.goal.hints") : t("session.goal.noHints"),
    rules.reteach_loops ? t("session.goal.loops") : t("session.goal.noLoops"),
    rules.timer ? t("session.goal.timer") : t("session.goal.noTimer"),
  ];
  const own = session.goal !== session.concept.title.ar;
  return (
    <Stage title={title(session.concept.title)} lead={t("session.goal.lead", { title: title(session.concept.title) })} action={<Go moves={moves}>{t("session.goal.go")}</Go>}>
      {own ? (
        <div className="border-s-3 border-accent ps-4">
          <p className="text-sm text-muted">{t("session.goal.yours")}</p>
          <p dir="auto" className="text-lg">{session.goal}</p>
        </div>
      ) : null}
      <div>
        <h2 className="text-sm text-muted">{t("session.goal.rules", { mode: t(`common.mode.${session.mode}`) })}</h2>
        <ul className="mt-2 grid gap-2">
          {lines.map((line) => <li key={line} className="flex items-start gap-3"><Check aria-hidden className="mt-1 size-5 text-accent-ink" strokeWidth={2} />{line}</li>)}
        </ul>
      </div>
    </Stage>
  );
}

function Taught({ explanation }: { explanation: Schemas["ExplanationView"] }) {
  return (
    <article className="grid gap-5">
      <Prose text={explanation.body} className="text-lg" />
      <div className="flex flex-wrap items-center gap-4">
        <SourceLink source={explanation.source} />
        {explanation.source ? null : <DemoTag show={explanation.synthetic} />}
      </div>
    </article>
  );
}

const PIECE = { small: 1, medium: 2, large: Infinity } as const;

/** The explanation in the pieces the learner asked for in their strategy. Nothing is skipped, only paced. */
function Explain({ session, moves }: StepProps) {
  const { t } = useTranslation();
  const { data } = useQuery(cortexQuery);
  const { explanation } = session;
  const paragraphs = explanation?.body.split("\n").filter((line) => line.trim()) ?? [];
  const piece = PIECE[data?.profile.chunk ?? "large"];
  const [turns, setTurns] = useState(1);
  const shown = Math.min(paragraphs.length, turns * piece);
  const more = shown < paragraphs.length;
  return (
    <Stage
      title={t("session.step.explain")} lead={t("session.explain.hidden")}
      action={more ? <Button tone="primary" size="lg" className="flex-1 lg:flex-none" onClick={() => setTurns(turns + 1)}>{t("session.explain.more")}</Button> : <Go moves={moves}>{t("session.explain.go")}</Go>}
    >
      {explanation ? <div aria-live="polite"><Taught explanation={more ? { ...explanation, body: paragraphs.slice(0, shown).join("\n") } : explanation} /></div> : <p className="text-muted">{t("concept.noExplain")}</p>}
    </Stage>
  );
}

function Model({ session, moves }: StepProps) {
  const { t } = useTranslation();
  return (
    <Stage wide title={t("session.step.model")} action={<Go moves={moves}>{t("session.model.go")}</Go>}>
      {session.visual ? <Figure figure={session.visual} /> : null}
      {session.explanation ? (
        <details>
          <summary className="tap inline-flex cursor-pointer items-center text-sm font-semibold text-action-ink">{t("session.model.text")}</summary>
          <div className="pt-3"><Prose text={session.explanation.body} /></div>
        </details>
      ) : null}
    </Stage>
  );
}

function Breath({ moves }: StepProps) {
  const { t } = useTranslation();
  return (
    <Stage
      title={t("session.pauseStep.title")} lead={t("session.pauseStep.body")}
      action={<><Go moves={moves}>{t("session.pauseStep.ready")}</Go><Go moves={moves} reread>{t("session.pauseStep.reread")}</Go></>}
    >
      <div aria-hidden className="grid place-items-center py-8"><div className="breath" /></div>
    </Stage>
  );
}

function Recall({ session, moves }: StepProps) {
  const { t } = useTranslation();
  if (!session.question) return null;
  return (
    <Stage title={t("session.step.recall")} lead={t("session.recall.body")} action={<Go moves={moves}>{t("session.recall.go")}</Go>}>
      <div className="paper rounded-card p-6"><QuestionHead question={session.question} /></div>
    </Stage>
  );
}

function Answering({ session, moves }: StepProps) {
  const { t } = useTranslation();
  if (!session.question) return null;
  return (
    <Stage title={t("question.answered", { number: session.question_number })}>
      <AnswerForm key={`${session.question.id}-${session.question_number}`} question={session.question} busy={moves.answer.isPending} onSend={(sent) => moves.answer.mutate({ ...sent, expected_step: "answer" })} />
    </Stage>
  );
}

function Analysis({ session, moves }: StepProps) {
  const { t } = useTranslation();
  const { feedback, question } = session;
  if (!feedback || !question) return null;
  return (
    <Stage
      title={t("session.step.analysis")}
      action={<Go moves={moves}>{feedback.result === "correct" ? t("session.analysis.goRight") : t("session.analysis.goWrong")}</Go>}
    >
      <Verdict feedback={feedback} />
      <Parts question={question} parts={feedback.parts} />
    </Stage>
  );
}

function Correcting({ session, moves }: StepProps) {
  const { t } = useTranslation();
  const { feedback, question, mistake } = session;
  if (!feedback || !question) return null;
  const wrong = feedback.result === "incorrect" || feedback.result === "partial";
  const again = wrong && session.rules.reteach_loops > 0;
  return (
    <Stage title={t("session.step.correction")} action={<Go moves={moves}>{again ? t("session.correction.goReteach") : t("session.correction.goOn")}</Go>}>
      <div className="border-b border-line pb-5"><Prose text={question.prompt} /></div>
      <Correction question={question} feedback={feedback} />
      {mistake ? <div className="rounded-card border border-line bg-sunken p-5 sm:p-6"><MistakeDna mistake={mistake} inSession /></div> : null}
      {session.visual ? (
        <details>
          <summary className="tap inline-flex cursor-pointer items-center text-sm font-semibold text-action-ink">{t("session.correction.figure")}</summary>
          <div className="pt-3"><Figure figure={session.visual} /></div>
        </details>
      ) : null}
    </Stage>
  );
}

function Reteach({ session, moves }: StepProps) {
  const { t } = useTranslation();
  const { explanation } = session;
  return (
    <Stage
      wide={Boolean(session.visual)}
      title={explanation ? t(`concept.variant.${explanation.variant}`) : t("session.step.reteach")} lead={t("session.reteach.lead")}
      action={<Go moves={moves}>{t("session.reteach.go")}</Go>}
    >
      {explanation ? <Taught explanation={explanation} /> : null}
      {session.visual ? <Figure figure={session.visual} /> : null}
    </Stage>
  );
}

function Connect({ session, moves }: StepProps) {
  const { t } = useTranslation();
  const title = useTitle();
  return (
    <Stage title={t("session.step.connect")} lead={t("session.connect.lead")} action={<Go moves={moves}>{t("session.connect.go")}</Go>}>
      <ul className="grid gap-5">
        {session.links.map((link) => (
          <li key={link.id} className="border-s-3 border-accent ps-4">
            <p className="text-lg font-semibold">{title(link.title)}</p>
            <p dir="auto" className="text-muted"><Mixed>{link.reason}</Mixed></p>
          </li>
        ))}
      </ul>
    </Stage>
  );
}

function Place({ session, moves }: StepProps) {
  const { t } = useTranslation();
  const title = useTitle();
  const { concept } = session;
  const map = useQuery(mindmapQuery(concept.subject_id));
  const nodes = map.data?.nodes ?? [];
  const known = nodes.some((node) => node.concept_id === concept.id);
  const [label, setLabel] = useState(title(concept.title));
  const [parent, setParent] = useState("");
  const [link, setLink] = useState("");
  const add = useAction(
    () =>
      ok(api.POST("/api/v1/memory/mindmap", {
        body: { subject_id: concept.subject_id, concept_id: concept.id, label: label.trim(), parent_id: parent || null, link_label: link.trim() || null },
      })),
    { done: t("session.map.added"), then: () => void queries.invalidateQueries({ queryKey: ["mindmap"] }), keep: true },
  );
  const placed = known || add.isSuccess;
  return (
    <Stage title={t("session.step.map")} lead={t("session.map.lead")} action={<Go moves={moves}>{placed ? t("session.map.go") : t("session.map.skip")}</Go>}>
      {map.isPending ? <Skeleton className="h-56" /> : placed ? (
        <p className="flex items-center gap-3"><Check aria-hidden className="size-5 text-good" strokeWidth={2.2} />{t("session.map.already")}</p>
      ) : (
        <form className="paper grid gap-5 rounded-card p-5 sm:p-6" onSubmit={(event) => { event.preventDefault(); if (label.trim()) add.mutate(); }}>
          <Field label={t("session.map.label")}><Input required maxLength={80} value={label} onChange={(event) => setLabel(event.target.value)} /></Field>
          <div className="grid gap-5 sm:grid-cols-2">
            <Field label={t("session.map.under")}>
              <Select value={parent} onChange={(event) => setParent(event.target.value)}>
                <option value="">{t("session.map.root")}</option>
                {nodes.map((node) => <option key={node.id} value={node.id}>{node.label}</option>)}
              </Select>
            </Field>
            {parent ? <Field label={t("session.map.link")} optional hint={t("session.map.linkHint")}><Input maxLength={60} value={link} onChange={(event) => setLink(event.target.value)} /></Field> : null}
          </div>
          <div><Button type="submit" busy={add.isPending} disabled={!label.trim()}>{t("session.map.add")}</Button></div>
        </form>
      )}
      {session.visual ? <Figure figure={session.visual} /> : null}
    </Stage>
  );
}

function Tally({ session }: { session: Session }) {
  const { t } = useTranslation();
  const format = useFormat();
  const { result } = session;
  if (!result) return null;
  return (
    <p className="num text-muted">
      {t("session.done.answers", { correct: result.correct, answered: result.answered })}، {t("session.done.time", { duration: format.duration(result.minutes) })}
    </p>
  );
}

function Return({ session, moves }: StepProps) {
  const { t } = useTranslation();
  const format = useFormat();
  const schedule = useQuery(scheduleQuery(session.concept.id));
  const item = schedule.data?.item;
  return (
    <Stage title={t("session.step.schedule")} lead={t("session.schedule.lead")} action={<Go moves={moves}>{t("session.schedule.go")}</Go>}>
      {schedule.isPending ? <Skeleton className="h-28" /> : (
        <div className="paper rounded-card p-6">
          <p className="text-xl">{item ? t("session.schedule.next", { when: format.relative(item.due_on) }) : t("session.schedule.none")}</p>
          {item ? <p className="mt-1 text-muted">{format.day(item.due_on)}</p> : null}
          {item ? <Reasons reasons={item.reasons} open className="mt-3" /> : null}
        </div>
      )}
      <Tally session={session} />
    </Stage>
  );
}

/** Only for saying which way a state moved. A weak concept is known to be weak, which still counts as less than building. */
const RANK = { unseen: 0, weak: 1, learning: 2, review: 3, mastered: 4 } as const;

function Done({ session }: { session: Session }) {
  const { t } = useTranslation();
  const title = useTitle();
  const home = useQuery(homeQuery);
  const universe = useQuery(universeQuery);
  const { result, concept } = session;
  if (!result) return null;
  const { after, before } = result;
  const lit = after.state === "mastered" && before !== "mastered";
  const rank = RANK[after.state] - RANK[before];
  const missing = after.missing as Record<string, number>;
  const parts = [
    missing.correct ? t("session.done.missingCorrect", { count: missing.correct }) : "",
    missing.days ? t("session.done.missingDays", { count: missing.days }) : "",
  ].filter(Boolean);
  const subject = universe.data?.subjects.find((item) => item.subject_id === concept.subject_id);
  const next = home.data?.student?.next_action;
  return (
    <Stage title={lit ? t("session.done.lit") : t("session.done.title")}>
      <div className="grid items-center gap-7 sm:grid-cols-[13rem_minmax(0,1fr)]">
        <div className={cx("relative mx-auto aspect-[3/5] w-44 overflow-hidden rounded-t-full rounded-b-control sm:w-full", lit && "lit")}>
          {subject ? <Niche code={subject.code} stage={subject.stage} className="absolute inset-0 size-full object-cover object-[50%_58%]" /> : null}
        </div>
        <div className="grid gap-3">
          <p className="flex items-center gap-3 text-xl"><Lamp state={after.state} className="size-9" />{title(concept.title)}</p>
          <p>
            {lit
              ? t("session.done.litBody", { title: title(concept.title) })
              : t(`session.done.${rank > 0 ? "better" : rank < 0 ? "worse" : "same"}`, { before: t(`common.state.${before}`), after: t(`common.state.${after.state}`) })}
          </p>
          {after.state !== "mastered" && parts.length ? <p className="text-muted">{t("session.done.missing", { parts: parts.join("، ") })}</p> : null}
          <Tally session={session} />
        </div>
      </div>
      {next ? (
        <div className="paper rounded-card p-5 sm:p-6">
          <h2 className="text-sm text-muted">{t("session.done.next")}</h2>
          <p className="mt-0.5 text-lg font-semibold"><NextTitle next={next} /></p>
          <Reasons reasons={next.reasons.slice(0, 2)} open className="mt-1.5" />
          <ButtonLink to={nextPath(next)} tone="lit" className="mt-4">{t(`home.next.do.${next.kind}`)}</ButtonLink>
        </div>
      ) : null}
      <div className="flex flex-wrap gap-3">
        <ButtonLink to="/">{t("session.done.home")}</ButtonLink>
        <ButtonLink to={`/concepts/${concept.id}`} tone="plain">{t("session.done.concept")}</ButtonLink>
      </div>
    </Stage>
  );
}
