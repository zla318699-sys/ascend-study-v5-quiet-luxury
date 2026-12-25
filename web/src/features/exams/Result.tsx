import { useQuery } from "@tanstack/react-query";
import { BookOpenText, ChevronDown, CircleCheck, CircleDashed, CircleX, UserRoundCheck, type LucideIcon } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";
import type { Schemas } from "@/api/client";
import { studyPath } from "@/app/paths";
import { ButtonLink, Go } from "@/ds/button";
import { Rows } from "@/ds/chart";
import { cx } from "@/ds/cx";
import { Choices } from "@/ds/field";
import { DemoTag, Loaded, Page, Panel, Skeleton } from "@/ds/layout";
import { Ring } from "@/ds/mastery";
import { Mixed, Prose } from "@/ds/mixed";
import { AnswerInput } from "@/features/learn/question/AnswerInput";
import { Correction, Parts, Verdict } from "@/features/learn/question/Feedback";
import { useFormat, useTitle } from "@/i18n/format";
import { resultQuery } from "./data";

type Item = Schemas["ResultItem"];
const LOOK: Record<Schemas["FeedbackView"]["result"], { icon: LucideIcon; tone: string }> = {
  correct: { icon: CircleCheck, tone: "text-good" },
  partial: { icon: CircleDashed, tone: "text-warn" },
  incorrect: { icon: CircleX, tone: "text-bad" },
  needs_review: { icon: UserRoundCheck, tone: "text-muted" },
};

export function Component() {
  const { t } = useTranslation();
  const { attemptId = "" } = useParams();
  const query = useQuery(resultQuery(attemptId));
  if (!query.data) return <Page title={t("result.back")} hideTitle><Loaded query={query} skeleton={<Skeleton className="h-96" />}>{() => null}</Loaded></Page>;
  return <Result data={query.data} />;
}

function Result({ data }: { data: Schemas["ExamResult"] }) {
  const { t } = useTranslation();
  const title = useTitle();
  const format = useFormat();
  const [show, setShow] = useState<"all" | "wrong">("all");
  const wrong = data.items.filter((item) => item.feedback?.result !== "correct");
  const weakest = data.by_concept.find((item) => item.earned < item.points);
  return (
    <Page
      title={t("result.title", { title: data.title })} eyebrow={<Go to="/exams" className="tap inline-flex items-center text-action-ink">{t("result.back")}</Go>}
      actions={<><ButtonLink to="/mistakes">{t("exams.mistakes")}</ButtonLink><ButtonLink to={`/exams/rescue/${data.subject_id}`}>{t("exams.rescue")}</ButtonLink></>}
    >
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
        <Panel tone="chrome" className="flex flex-wrap items-center gap-7 p-7">
          <Ring size={148} stroke={12} share={data.percent / 100} label={format.percent(data.percent)}><span className="num text-3xl font-light">{format.percent(data.percent)}</span></Ring>
          <div className="grid gap-1">
            <p className="num text-xl">{t("result.score", { earned: format.number(data.earned), max: format.number(data.max_score) })}</p>
            <p className="text-chrome-muted">{t("result.used", { duration: format.duration(data.minutes_used) })}</p>
            {data.submitted_by === "deadline" ? <p className="text-sm text-chrome-muted">{t("result.deadline")}</p> : null}
            {data.waiting_for_review ? <p className="text-sm text-chrome-muted">{t("result.waiting", { count: data.waiting_for_review })}</p> : null}
            <span className="mt-1"><DemoTag show={data.synthetic} /></span>
          </div>
        </Panel>
        <Panel title={t("result.concepts")}>
          <Rows
            title={t("result.concepts")} unit="%" max={100}
            bars={data.by_concept.map((item) => ({ key: item.concept_id, label: title(item.title), value: (100 * item.earned) / item.points, shown: t("result.points", { earned: format.number(item.earned), points: format.number(item.points) }) }))}
          />
        </Panel>
        {weakest ? (
          <Panel className="flex flex-wrap items-center justify-between gap-4 lg:col-span-2">
            <div><h2 className="text-sm text-muted">{t("result.weakest")}</h2><p className="text-lg font-semibold">{title(weakest.title)}</p></div>
            <ButtonLink tone="primary" icon={BookOpenText} to={studyPath(weakest.concept_id)}>{t("result.study")}</ButtonLink>
          </Panel>
        ) : <p className="text-lg lg:col-span-2">{t("result.allRight")}</p>}
      </div>
      <section className="mt-9">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-4">
          <h2 className="text-xl">{t("result.items")}</h2>
          {wrong.length && wrong.length < data.items.length ? <Choices silent legend={t("result.items")} value={show} onChange={setShow} options={(["all", "wrong"] as const).map((item) => ({ value: item, label: t(`result.show.${item}`) }))} /> : null}
        </div>
        <ul className="grid gap-3">{(show === "all" ? data.items : wrong).map((item) => <Entry key={item.question.id} item={item} />)}</ul>
      </section>
    </Page>
  );
}

function Entry({ item }: { item: Item }) {
  const { t } = useTranslation();
  const format = useFormat();
  const { feedback, question } = item;
  const look = LOOK[feedback?.result ?? "incorrect"];
  return (
    <li>
      <details className="paper group rounded-card">
        <summary className="flex cursor-pointer list-none items-center gap-4 rounded-card p-5 [&::-webkit-details-marker]:hidden">
          <look.icon role="img" aria-label={t(`common.result.${feedback?.result ?? "incorrect"}`)} className={cx("size-7 shrink-0", look.tone)} strokeWidth={1.6} />
          <span className="min-w-0 flex-1">
            <span className="num block text-sm text-muted">{t("question.answered", { number: item.position })}، {item.earned === null ? t("result.pending") : t("result.points", { earned: format.number(item.earned), points: format.number(item.points) })}</span>
            <span dir="auto" className="line-clamp-2 font-semibold"><Mixed>{question.prompt}</Mixed></span>
          </span>
          <ChevronDown aria-hidden className="size-5 shrink-0 text-muted transition-transform duration-(--normal) group-open:rotate-180" />
        </summary>
        <div className="grid gap-7 border-t border-line p-5 sm:p-7">
          <Prose text={question.prompt} />
          <section>
            <h3 className="mb-2 text-sm text-muted">{t("result.yours")}</h3>
            {item.answer && item.answer.kind !== "unknown" ? <AnswerInput question={question} value={item.answer} onChange={() => undefined} disabled /> : <p>{item.answer ? t("question.unknown") : t("result.blank")}</p>}
          </section>
          {feedback ? <><Verdict feedback={feedback} /><Parts question={question} parts={feedback.parts} /><Correction question={question} feedback={feedback} /></> : null}
        </div>
      </details>
    </li>
  );
}
