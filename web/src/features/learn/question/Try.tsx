import { useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { api, ok, type Schemas } from "@/api/client";
import { useAction } from "@/api/query";
import { setNova } from "@/app/nova/store";
import { useTitle } from "@/i18n/format";
import { Lamp } from "@/ds/mastery";
import { AnswerForm, QuestionHead, type Sent } from "./AnswerForm";
import type { Question } from "./AnswerInput";
import { Correction, Parts, Verdict } from "./Feedback";
import { MistakeDna } from "./MistakeDna";

type Outcome = Schemas["PracticeOutcome"];

/** One question outside a session: attempt, verdict, correction, diagnosis. Mount with `key={question.id}`. */
export function Try({ question, onDone, after }: { question: Question; onDone?: (outcome: Outcome) => void; after: ReactNode }) {
  const { t } = useTranslation();
  const title = useTitle();
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const answer = useAction(
    (body: Sent) => ok(api.POST("/api/v1/practice/{question_id}/answers", { params: { path: { question_id: question.id } }, body })),
    {
      then: (result) => {
        setOutcome(result);
        setNova(result.feedback.result === "correct" ? "success" : "retry");
        onDone?.(result);
      },
    },
  );
  if (!outcome) return <AnswerForm question={question} busy={answer.isPending} onSend={(sent) => answer.mutate(sent)} />;
  return (
    <div className="stage grid gap-7">
      <QuestionHead question={question} />
      <Verdict feedback={outcome.feedback} />
      <Parts question={question} parts={outcome.feedback.parts} />
      <Correction question={question} feedback={outcome.feedback} />
      {outcome.mistake ? <div className="rounded-card border border-line bg-sunken p-5 sm:p-6"><MistakeDna mistake={outcome.mistake} /></div> : null}
      <p className="flex items-center gap-3 text-sm text-muted">
        <Lamp state={outcome.mastery.state} className="size-7" label={false} />
        {t("practice.mastery", { title: title(question.concept_title), state: t(`common.state.${outcome.mastery.state}`) })}
      </p>
      <div className="flex flex-wrap gap-3">{after}</div>
    </div>
  );
}
