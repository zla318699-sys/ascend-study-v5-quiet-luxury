import { BookMarked, Check, CircleCheck, CircleDashed, CircleX, FlaskConical, UserRoundCheck, X } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { Schemas } from "@/api/client";
import { labPath } from "@/app/paths";
import type { Words } from "@/i18n";
import { ButtonLink, Go } from "@/ds/button";
import { cx } from "@/ds/cx";
import { DemoTag } from "@/ds/layout";
import { Code, Mixed, Prose } from "@/ds/mixed";
import { useFormat } from "@/i18n/format";
import type { Answer, Question } from "./AnswerInput";

type Result = Schemas["FeedbackView"];
type Solution = Schemas["SolutionBody"];

const LOOK = {
  correct: { icon: CircleCheck, tone: "bg-good-soft text-good border-good/30" },
  partial: { icon: CircleDashed, tone: "bg-warn-soft text-warn border-warn/30" },
  incorrect: { icon: CircleX, tone: "bg-bad-soft text-bad border-bad/30" },
  needs_review: { icon: UserRoundCheck, tone: "bg-sunken text-text border-line" },
} as const;

/** The verdict in words first. Colour and icon only agree with it. */
export function Verdict({ feedback }: { feedback: Result }) {
  const { t } = useTranslation();
  const format = useFormat();
  const look = LOOK[feedback.result];
  // A code from the grader, or a sentence the teacher wrote by hand.
  const note = feedback.note as keyof Words["feedback"]["note"] | null;
  return (
    <div role="status" className={cx("flex items-start gap-4 rounded-card border p-5", look.tone)}>
      <look.icon aria-hidden className="mt-0.5 size-8" strokeWidth={1.6} />
      <div className="text-text">
        <h2 className="text-xl">{t(`feedback.title.${feedback.result}`)}</h2>
        <p className="text-sm">{t(`feedback.body.${feedback.result}`)}</p>
        {note ? <p dir="auto" className="mt-1 text-sm font-semibold">{t(`feedback.note.${note}`, { defaultValue: note })}</p> : null}
        {feedback.result === "partial" ? <p className="num mt-1 text-sm">{t("feedback.score", { percent: format.share(feedback.score) })}</p> : null}
      </div>
    </div>
  );
}

export function Parts({ parts, question }: { parts: Schemas["PartView"][]; question: Question }) {
  const { t } = useTranslation();
  if (parts.length < 2) return null;
  const { payload } = question;
  // A blank has no words of its own: the grader can only name it by its key.
  const name = (part: Schemas["PartView"]) => (payload.kind === "cloze" ? t("question.blank", { number: payload.blanks.indexOf(part.id) + 1 }) : part.label);
  const shown = payload.kind === "cloze" ? [...parts].sort((a, b) => payload.blanks.indexOf(a.id) - payload.blanks.indexOf(b.id)) : parts;
  return (
    <section>
      <h3 className="mb-2 text-sm text-muted">{t("feedback.parts")}</h3>
      <ul className="grid gap-1.5">
        {shown.map((part) => (
          <li key={part.id} className="flex items-start gap-2.5">
            {part.ok ? (
              <Check role="img" aria-label={t("feedback.partOk")} className="mt-1 size-5 text-good" strokeWidth={2.2} />
            ) : (
              <X role="img" aria-label={t("feedback.partNo")} className="mt-1 size-5 text-bad" strokeWidth={2.2} />
            )}
            <span dir="auto"><Mixed>{name(part)}</Mixed></span>
          </li>
        ))}
      </ul>
    </section>
  );
}

/** The key in the question's own terms: option texts, filled blanks, the real order. Reached only after an attempt. */
export function SolutionView({ question, solution }: { question: Question; solution: Solution }) {
  const { t } = useTranslation();
  const { payload } = question;
  const list = (items: string[]) => (
    <ul className="grid gap-1.5">{items.map((item) => <li key={item} dir="auto" className="font-semibold"><Mixed>{item}</Mixed></li>)}</ul>
  );
  const pairs = (rows: [string, string][]) => (
    <dl className="grid gap-2">
      {rows.map(([name, value]) => (
        <div key={name} className="flex flex-wrap gap-x-3">
          <dt dir="auto" className="text-muted"><Mixed>{`${name}:`}</Mixed></dt>
          <dd dir="auto" className="font-semibold"><Mixed>{value}</Mixed></dd>
        </div>
      ))}
    </dl>
  );
  const first = (values: unknown) => (Array.isArray(values) ? String(values[0] ?? "") : String(values ?? ""));
  const key = () => {
    switch (payload.kind) {
      case "mcq":
      case "simulation":
        return list(payload.options.filter((option) => solution.option_ids?.includes(option.id)).map((option) => option.text));
      case "true_false":
        return <p className="font-semibold">{solution.value ? t("question.yes") : t("question.no")}</p>;
      case "cloze": {
        const blanks = (solution.blanks ?? {}) as Record<string, unknown>;
        return (
          <p dir="auto" className="leading-loose">
            {payload.text.split(/\[\[([\w-]+)\]\]/).map((part, index) =>
              index % 2 ? <mark key={index} className="mx-1 rounded-xs bg-accent-soft px-1.5 font-semibold text-accent-ink"><Mixed>{first(blanks[part])}</Mixed></mark> : <Mixed key={index}>{part}</Mixed>,
            )}
          </p>
        );
      }
      case "ordering":
        return (
          <ol className="grid list-decimal gap-1.5 ps-6 marker:text-accent-ink">
            {(solution.order ?? []).map((id) => <li key={id} dir="auto"><Mixed>{payload.items.find((item) => item.id === id)?.text ?? ""}</Mixed></li>)}
          </ol>
        );
      case "matching": {
        const right = (solution.pairs ?? {}) as Record<string, string>;
        return pairs(payload.left.map((item) => [item.text, payload.right.find((option) => option.id === right[item.id])?.text ?? ""]));
      }
      case "code_trace": {
        const fields = (solution.fields ?? {}) as Record<string, unknown>;
        return pairs(payload.fields.map((item) => [item.text, first(fields[item.id])]));
      }
      case "sql":
        return <Code code={solution.sql ?? ""} />;
      default:
        return null;
    }
  };
  const shown = key();
  return (
    <section className="grid gap-3">
      {shown ? <div><h3 className="mb-2 text-sm text-muted">{t("feedback.answer")}</h3>{shown}</div> : null}
      {solution.model_answer ? (
        <div><h3 className="mb-2 text-sm text-muted">{t("feedback.model")}</h3><Prose text={solution.model_answer} /></div>
      ) : null}
    </section>
  );
}

export function SourceLink({ source }: { source: Schemas["Source"] | null }) {
  const { t } = useTranslation();
  if (!source) return null;
  return (
    <span className="inline-flex flex-wrap items-center gap-x-2.5 gap-y-1 text-sm">
      <Go to={`/library/${source.document_id}${source.page_number ? `?page=${source.page_number}` : ""}`} className="tap inline-flex items-center gap-2 text-action-ink underline underline-offset-4">
        <BookMarked aria-hidden className="size-4" strokeWidth={1.75} />
        <span><bdi>{source.title}</bdi>{source.page_number ? `، ${t("common.source.page", { page: source.page_number })}` : ""}{source.section ? <>، <bdi>{source.section}</bdi></> : null}</span>
      </Go>
      <DemoTag show={source.synthetic} />
    </span>
  );
}

/** Everything an attempt earns: the key, the reason and where it is written. */
export function Correction({ question, feedback, answer }: { question: Question; feedback: Result; answer?: Answer | null }) {
  const { t } = useTranslation();
  const { payload } = question;
  return (
    <div className="grid gap-6">
      {feedback.result === "correct" && answer ? null : <SolutionView question={question} solution={feedback.solution} />}
      <section>
        <h3 className="mb-2 text-sm text-muted">{t("feedback.why")}</h3>
        <Prose text={feedback.explanation} />
      </section>
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
        <SourceLink source={feedback.source} />
        {payload.kind === "simulation" ? (
          <ButtonLink size="sm" icon={FlaskConical} to={labPath(payload.lab_id, payload.scenario_id)}>{t("feedback.seeLab")}</ButtonLink>
        ) : null}
      </div>
    </div>
  );
}
