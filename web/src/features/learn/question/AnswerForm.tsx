import { Lightbulb } from "lucide-react";
import { useRef, useState, type FormEvent, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { Schemas } from "@/api/client";
import { Button } from "@/ds/button";
import { Check, Choices } from "@/ds/field";
import { Chip, DemoTag } from "@/ds/layout";
import { Mixed, Prose } from "@/ds/mixed";
import { AnswerInput, firstAnswer, isComplete, type Answer, type Question } from "./AnswerInput";

export type Sent = Schemas["PracticeAnswer"];
type Level = 1 | 2 | 3;
const LEVELS: readonly Level[] = [1, 2, 3];

const newKey = () => crypto.randomUUID();

export function QuestionHead({ question, children }: { question: Question; children?: ReactNode }) {
  const { t } = useTranslation();
  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <Chip>{t(`question.kind.${question.payload.kind ?? "mcq"}`)}</Chip>
        <Chip>{t("question.difficulty", { level: t(`common.difficulty.${question.difficulty as Level}`) })}</Chip>
        <DemoTag show={question.synthetic} />
        {children}
      </div>
      <Prose text={question.prompt} className="text-xl leading-[1.75]!" />
    </div>
  );
}

/**
 * Collects one attempt. The key is made once per question, so a retry after a lost connection is the same attempt and
 * not a second one. Mount it with `key={question.id}`.
 */
export function AnswerForm({ question, onSend, busy, error, children }: {
  question: Question; onSend: (sent: Sent) => void; busy: boolean; error?: ReactNode; children?: ReactNode;
}) {
  const { t } = useTranslation();
  const [answer, setAnswer] = useState<Answer | null>(() => firstAnswer(question.payload));
  const [confidence, setConfidence] = useState<Level | null>(null);
  const [flagged, setFlagged] = useState(false);
  const [hint, setHint] = useState(false);
  const [asked, setAsked] = useState(false);
  const attempt = useRef<{ key: string; began: number } | null>(null);
  attempt.current ??= { key: newKey(), began: performance.now() };
  const ready = isComplete(question.payload, answer);
  const send = (value: Answer) =>
    onSend({
      answer: value,
      confidence,
      wording_flagged: flagged,
      response_ms: Math.min(3_600_000, Math.round(performance.now() - (attempt.current?.began ?? 0))),
      idempotency_key: attempt.current?.key ?? newKey(),
    });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    setAsked(true);
    if (answer && ready) send(answer);
  };
  return (
    <form onSubmit={submit} className="grid gap-6">
      <QuestionHead question={question}>{children}</QuestionHead>
      <AnswerInput question={question} value={answer} onChange={setAnswer} disabled={busy} />
      {question.hint ? (
        hint ? (
          <div className="flex gap-3 rounded-control border border-accent/40 bg-accent-soft p-4 text-sm">
            <Lightbulb aria-hidden className="mt-0.5 size-5 text-accent-ink" strokeWidth={1.75} />
            <p><span className="font-semibold">{t("question.hintShown")}: </span><Mixed>{question.hint}</Mixed></p>
          </div>
        ) : (
          <div><Button tone="plain" size="sm" icon={Lightbulb} onClick={() => setHint(true)} className="-ms-3">{t("question.hint")}</Button></div>
        )
      ) : null}
      <div className="grid gap-3 border-t border-line pt-5">
        <Choices
          legend={t("question.sure")} disabled={busy}
          value={confidence ? (String(confidence) as "1" | "2" | "3") : null}
          options={LEVELS.map((level) => ({ value: String(level) as "1" | "2" | "3", label: t(`common.confidence.${level}`) }))}
          onChange={(value) => setConfidence(Number(value) as Level)}
        />
        <p className="text-sm text-muted">{t("question.sureHint")}</p>
        <Check checked={flagged} disabled={busy} onChange={(event) => setFlagged(event.target.checked)} className="text-sm">{t("question.flag")}</Check>
      </div>
      {error}
      {asked && !ready ? <p role="alert" className="text-sm text-bad">{t("question.incomplete")}</p> : null}
      <div className="flex flex-wrap gap-3">
        <Button type="submit" tone="primary" size="lg" busy={busy}>{t("question.submit")}</Button>
        <Button size="lg" disabled={busy} onClick={() => send({ kind: "unknown" })}>{t("question.unknown")}</Button>
      </div>
    </form>
  );
}

