import { useQuery } from "@tanstack/react-query";
import { AlarmClock, Check, LifeBuoy, SlidersHorizontal } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useSearchParams } from "react-router";
import { api, ok, type Schemas } from "@/api/client";
import { attemptsQuery, cortexQuery, examsQuery, homeQuery } from "@/api/queries";
import { useAction } from "@/api/query";
import { Button, ButtonLink, Go } from "@/ds/button";
import { RangeBar, Rows } from "@/ds/chart";
import { Dialog } from "@/ds/dialog";
import { Chip, DemoTag, Empty, Loaded, Page, Panel, Skeleton } from "@/ds/layout";
import { SubjectSelect } from "@/features/shared/pick";
import { useFormat, useTitle } from "@/i18n/format";
import { frequencyQuery } from "./data";

type Exam = Schemas["ExamView"];
const KINDS = ["class", "historical", "mock", "custom"] as const satisfies readonly Exam["kind"][];

export function Component() {
  const { t } = useTranslation();
  const [params, setParams] = useSearchParams();
  const subject = params.get("subject") ?? "";
  const exams = useQuery(examsQuery(subject || undefined));
  const attempts = useQuery(attemptsQuery);
  const [entering, setEntering] = useState<string | null>(params.get("open"));
  const running = attempts.data?.items.find((item) => item.status === "in_progress");
  const chosen = exams.data?.items.find((item) => item.id === entering);
  return (
    <Page
      title={t("exams.title")} lead={t("exams.lead")}
      actions={
        <>
          <ButtonLink to="/mistakes">{t("exams.mistakes")}</ButtonLink>
          <ButtonLink tone="primary" icon={SlidersHorizontal} to={subject ? `/exams/new?subject=${subject}` : "/exams/new"}>{t("exams.custom")}</ButtonLink>
        </>
      }
    >
      <div className="grid gap-9">
        {running ? (
          <Panel tone="chrome" className="flex flex-wrap items-center gap-x-6 gap-y-4 p-6 sm:p-8">
            <AlarmClock aria-hidden className="size-9 text-accent" strokeWidth={1.4} />
            <div className="min-w-0 flex-1 basis-60">
              <h2 className="text-xl">{t("exams.running")}</h2>
              <p className="text-chrome-muted"><bdi>{running.title}</bdi>. {t("exams.runningBody")}</p>
            </div>
            <ButtonLink tone="lit" size="lg" to={`/exams/attempts/${running.id}`}>{t("exams.resume")}</ButtonLink>
          </Panel>
        ) : null}
        <Readiness />
        <section className="grid gap-5">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <h2 className="text-xl">{t("exams.list")}</h2>
            <SubjectSelect className="w-full sm:w-72" label={t("exams.subject")} all={t("exams.all")} value={subject} onChange={(id) => setParams(id ? { subject: id } : {}, { replace: true })} />
          </div>
          <Loaded query={exams} skeleton={<Skeleton className="h-72" />}>
            {({ items }) => items.length ? (
              <div className="grid gap-7">
                {KINDS.map((kind) => {
                  const some = items.filter((item) => item.kind === kind);
                  return some.length ? <Group key={`${kind}${subject}`} kind={kind} exams={some} blocked={Boolean(running)} onEnter={setEntering} /> : null;
                })}
              </div>
            ) : <Empty title={t("exams.empty")} body={t("exams.emptyBody")} action={<ButtonLink to="/exams/new">{t("exams.custom")}</ButtonLink>} />}
          </Loaded>
        </section>
        <div className="grid gap-6 lg:grid-cols-2">
          <Topics subject={subject} />
          <Results query={attempts} />
        </div>
      </div>
      {chosen ? <Enter exam={chosen} onClose={() => { setEntering(null); if (params.has("open")) setParams({}, { replace: true }); }} /> : null}
    </Page>
  );
}

const FOLD = 6;

function Group({ kind, exams, blocked, onEnter }: { kind: Exam["kind"]; exams: Exam[]; blocked: boolean; onEnter: (id: string) => void }) {
  const { t } = useTranslation();
  const [all, setAll] = useState(false);
  return (
    <div>
      <h3 className="mb-1 text-sm text-muted">{t(`exams.kind.${kind}`)}</h3>
      <ul className="grid gap-x-10 lg:grid-cols-2">{(all ? exams : exams.slice(0, FOLD)).map((exam) => <Row key={exam.id} exam={exam} blocked={blocked} onEnter={() => onEnter(exam.id)} />)}</ul>
      {exams.length > FOLD && !all ? <Button tone="plain" size="sm" className="-ms-3 mt-2" onClick={() => setAll(true)}>{t("exams.more", { count: exams.length - FOLD })}</Button> : null}
    </div>
  );
}

function Readiness() {
  const { t } = useTranslation();
  const title = useTitle();
  const format = useFormat();
  const query = useQuery(cortexQuery);
  const home = useQuery(homeQuery);
  const days = new Map(home.data?.student?.exams.map((item) => [item.subject_id, item.exam_on]));
  return (
    <section>
      <h2 className="text-xl">{t("exams.readiness")}</h2>
      <p className="mb-4 text-sm text-muted">{t("exams.readinessLead")}</p>
      <Loaded query={query} skeleton={<Skeleton className="h-52" />}>
        {({ readiness }) => readiness.length ? (
          <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {[...readiness].sort((a, b) => (a.exam_on ?? "9").localeCompare(b.exam_on ?? "9")).map((item) => {
              const on = item.exam_on ?? days.get(item.subject_id);
              const range = t("exams.range", { low: item.low, high: item.high });
              return (
                <Panel as="li" key={item.subject_id} className="flex flex-col gap-3">
                  <div className="flex items-start justify-between gap-3">
                    <h3 className="text-lg leading-snug">{title(item.title)}</h3>
                    <Chip tone={on ? "accent" : "plain"}>{on ? t("exams.on", { when: format.relative(on) }) : t("exams.noDate")}</Chip>
                  </div>
                  <p className="num text-2xl font-light">{range}</p>
                  <RangeBar low={item.low} high={item.high} label={range} />
                  <p className="text-sm text-muted">{t("exams.sure", { level: t(`common.level.${item.confidence}`), answers: item.attempts, coverage: format.share(item.coverage) })}</p>
                  {item.weakest.length ? <p className="text-sm"><span className="text-muted">{t("exams.weakest")}: </span>{item.weakest.map(title).join("، ")}</p> : null}
                  <ButtonLink size="sm" icon={LifeBuoy} className="mt-auto self-start" to={`/exams/rescue/${item.subject_id}`}>{t("exams.rescue")}</ButtonLink>
                </Panel>
              );
            })}
          </ul>
        ) : <Empty compact title={t("exams.noReadiness")} action={<ButtonLink to="/practice">{t("practice.title")}</ButtonLink>} />}
      </Loaded>
    </section>
  );
}

function Row({ exam, blocked, onEnter }: { exam: Exam; blocked: boolean; onEnter: () => void }) {
  const { t } = useTranslation();
  const format = useFormat();
  const used = exam.kind === "class" && exam.attempts > 0;
  return (
    <li className="flex items-center justify-between gap-4 border-b border-line py-4">
      <div className="min-w-0">
        <p className="leading-snug font-semibold"><bdi>{exam.title}</bdi></p>
        <p className="num mt-0.5 text-sm text-muted">
          {t("common.unit.questions", { count: exam.question_count })}، {format.duration(exam.minutes)}، {t("exams.points", { points: format.number(exam.total_points) })}
        </p>
        <p className="num mt-0.5 flex flex-wrap items-center gap-2 text-sm text-muted">
          {t("exams.tries", { count: exam.attempts })}{exam.best_percent === null ? null : `، ${t("exams.best", { percent: format.percent(exam.best_percent) })}`}
          <DemoTag show={exam.synthetic} />
        </p>
      </div>
      {used ? <Check aria-hidden className="size-6 text-good" strokeWidth={2} /> : <Button size="sm" disabled={blocked} aria-label={`${t("exams.start")}: ${exam.title}`} onClick={onEnter}>{t("exams.start")}</Button>}
    </li>
  );
}

export function Enter({ exam, onClose }: { exam: Exam; onClose: () => void }) {
  const { t } = useTranslation();
  const format = useFormat();
  const navigate = useNavigate();
  const start = useAction(() => ok(api.POST("/api/v1/exams/{exam_id}/attempts", { params: { path: { exam_id: exam.id } } })), { then: (attempt) => void navigate(`/exams/attempts/${attempt.id}`) });
  const rules = [
    t("exams.begin.time", { duration: format.duration(exam.minutes) }), t("exams.begin.keep"), t("exams.begin.close"), t("exams.begin.hints"),
    ...(exam.kind === "class" ? [t("exams.begin.once")] : []),
  ];
  return (
    <Dialog
      open onClose={onClose} title={t("exams.begin.title", { title: exam.title })}
      footer={<><Button onClick={onClose}>{t("common.do.cancel")}</Button><Button tone="primary" icon={AlarmClock} busy={start.isPending} onClick={() => start.mutate()}>{t("exams.begin.go")}</Button></>}
    >
      <ul className="grid gap-2.5">
        {rules.map((rule) => <li key={rule} className="flex items-start gap-3"><Check aria-hidden className="mt-1 size-5 text-accent-ink" strokeWidth={2} />{rule}</li>)}
      </ul>
    </Dialog>
  );
}

function Topics({ subject }: { subject: string }) {
  const { t } = useTranslation();
  const title = useTitle();
  const format = useFormat();
  const query = useQuery(frequencyQuery(subject));
  return (
    <Panel title={t("exams.topics")} action={query.data ? <DemoTag show={query.data.synthetic} /> : null}>
      <p className="mb-4 text-sm text-muted">{t("exams.topicsLead")}</p>
      {!subject ? <p>{t("exams.topicsPick")}</p> : (
        <Loaded query={query} compact>
          {(data) => (
            <>
              <p className="mb-3 text-sm font-semibold">{t("exams.papers", { count: data.papers })}</p>
              <Rows
                title={t("exams.topics")} unit={t("exams.topicUnit")} max={Math.max(1, data.papers)}
                bars={data.topics.map((topic) => ({
                  key: topic.concept_id, label: title(topic.title), value: topic.appearances, shown: t("common.of", { done: topic.appearances, total: topic.papers }),
                  ...(topic.years.length && { detail: t("exams.years", { years: topic.years.map((year) => format.text(String(year))).join("، ") }) }),
                }))}
              />
            </>
          )}
        </Loaded>
      )}
    </Panel>
  );
}

function Results({ query }: { query: ReturnType<typeof useQuery<Schemas["AttemptList"], Error>> }) {
  const { t } = useTranslation();
  const format = useFormat();
  return (
    <Panel title={t("exams.attempts")}>
      <Loaded query={query} compact>
        {({ items }) => {
          const done = items.filter((item) => item.status !== "in_progress");
          return done.length ? (
            <ul className="divide-y divide-line">
              {done.map((item) => (
                <li key={item.id}>
                  <Go to={`/exams/attempts/${item.id}/result`} className="flex min-h-14 items-center justify-between gap-4 rounded-xs py-2.5 text-text no-underline hover:text-action-ink">
                    <span className="min-w-0"><span className="block leading-snug font-semibold"><bdi>{item.title}</bdi></span><span className="text-sm text-muted">{format.relative(item.started_at)}، {t(`exams.status.${item.status}`)}</span></span>
                    <span className="num text-xl font-light">{item.percent === null ? "" : format.percent(item.percent)}</span>
                  </Go>
                </li>
              ))}
            </ul>
          ) : <Empty compact title={t("exams.noAttempts")} />;
        }}
      </Loaded>
    </Panel>
  );
}
