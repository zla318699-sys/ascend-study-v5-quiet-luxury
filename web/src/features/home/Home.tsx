import { useQuery } from "@tanstack/react-query";
import { Armchair, Check, FlaskConical, Hammer, History, Lightbulb, type LucideIcon } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useAdvice } from "@/api/advice";
import { api, ok, type Schemas } from "@/api/client";
import { homeQuery } from "@/api/queries";
import { useAction } from "@/api/query";
import { useMe } from "@/api/session";
import { advicePath, labPath, nextPath, studyPath } from "@/app/paths";
import { Button, ButtonLink, Go } from "@/ds/button";
import { Bars } from "@/ds/chart";
import { cx } from "@/ds/cx";
import { DemoTag, Empty, Loaded, Page, Panel, Skeleton, useHeading } from "@/ds/layout";
import { Reasons } from "@/ds/reasons";
import { Seal, useAchievementTitle } from "@/ds/seal";
import { useFormat, useTitle } from "@/i18n/format";
import { Arcade } from "./Arcade";
import { NextTitle } from "./next";

type Student = Schemas["StudentHome"];

export function Component() {
  const { t } = useTranslation();
  const query = useQuery(homeQuery);
  if (!query.data) return <Page title={t("shell.nav.home")} hideTitle><Loaded query={query} skeleton={<Waiting />}>{() => null}</Loaded></Page>;
  return query.data.student ? <World home={query.data.student} name={query.data.display_name} synthetic={query.data.synthetic} /> : null;
}

function Waiting() {
  return (
    <div className="grid gap-5">
      <Skeleton className="h-28 max-w-xl" />
      <Skeleton className="h-80" />
      <div className="grid gap-5 lg:grid-cols-3"><Skeleton /><Skeleton /><Skeleton /></div>
    </div>
  );
}

function World({ home, name, synthetic }: { home: Student; name: string; synthetic: boolean }) {
  const { t } = useTranslation();
  const { role } = useMe();
  const part = new Date().getHours() < 12 ? "morning" : "evening";
  const greeting = name ? t(`home.greeting.${part}`, { name: name.trim().split(/\s+/)[0] }) : t("home.hello");
  const heading = useHeading(t("shell.nav.home"));
  const lit = home.world.reduce((sum, item) => sum + item.mastered, 0);
  if (role !== "student") return null;
  return (
    <div className="pb-20">
      <section className="hero">
        <div className="mx-auto grid max-w-[86rem] items-end gap-6 px-4 pt-4 sm:px-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,27rem)] lg:pt-6">
          <div>
            <h1 ref={heading} tabIndex={-1} className="text-display outline-none"><bdi>{greeting}</bdi></h1>
            <p className="mt-2 max-w-xl text-muted">{t("home.lit", { count: lit })}</p>
            <div className="mt-3 flex flex-wrap items-center gap-3">
              <ButtonLink to="/room" tone="plain" icon={Armchair} className="-ms-5">{t("home.room")}</ButtonLink>
              <DemoTag show={synthetic} />
            </div>
          </div>
          <Next home={home} />
        </div>
        <Arcade world={home.world} />
      </section>
      <div className="mx-auto mt-6 grid max-w-[86rem] gap-5 px-4 sm:px-8 lg:grid-cols-12">
        <Missions missions={home.missions} className="lg:col-span-5" />
        <Today plan={home.plan} className="lg:col-span-4" />
        <div className="grid content-start gap-5 sm:grid-cols-2 lg:col-span-3 lg:grid-cols-1">
          <Memory due={home.due_reviews} />
          <Countdowns exams={home.exams} />
        </div>
        {home.assignments.length ? <Asked items={home.assignments} className="lg:col-span-12" /> : null}
        <Advice items={home.recommendations} className="lg:col-span-7" />
        <Week home={home} className="lg:col-span-5" />
        <Latest home={home} className="lg:col-span-12" />
      </div>
    </div>
  );
}

function Next({ home }: { home: Student }) {
  const { t } = useTranslation();
  const format = useFormat();
  const next = home.next_action;
  return (
    <section aria-label={t("home.next.label")} className="glass rounded-sheet p-5 sm:p-6">
      <h2 className="text-sm text-muted">{t("home.next.label")}</h2>
      <p className="mt-0.5 text-xl font-semibold"><NextTitle next={next} /></p>
      <Reasons reasons={next.reasons.slice(0, 2)} open className="mt-1.5" />
      <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2">
        <ButtonLink to={nextPath(next)} tone="lit" size="lg">{t(`home.next.do.${next.kind}`)}</ButtonLink>
        {next.minutes ? <span className="text-sm text-muted">{format.duration(next.minutes)}</span> : null}
      </div>
    </section>
  );
}

const MISSION: Record<Schemas["MissionView"]["kind"], LucideIcon> = { understand: Lightbulb, recall: History, repair: Hammer, apply: FlaskConical };

function Missions({ missions, className }: { missions: Schemas["Missions"]; className: string }) {
  const { t } = useTranslation();
  const title = useTitle();
  const open = missions.items.filter((item) => !item.completed_at);
  const path = (item: Schemas["MissionView"]) => {
    if (item.kind === "recall") return "/memory/review";
    if (item.kind === "repair") return "/mistakes";
    if (item.kind === "apply") return labPath();
    return item.concept_id ? studyPath(item.concept_id) : "/universe";
  };
  return (
    <Panel tone="chrome" className={cx("relative overflow-hidden", className)} title={t("home.missions.title")}>
      <div aria-hidden className="tiled pointer-events-none absolute inset-0 opacity-[0.05]" />
      {missions.items.length ? (
        <ul className="relative grid gap-1">
          {missions.items.map((item) => {
            const Icon = MISSION[item.kind];
            const done = Boolean(item.completed_at);
            const label = item.kind === "repair" && !item.concept_title ? t("home.missions.repairAny") : t(`home.missions.${item.kind}`, { title: title(item.concept_title) });
            return (
              <li key={item.id}>
                <Go to={path(item)} aria-current={done ? undefined : false} className="flex min-h-16 items-center gap-4 rounded-control px-2 py-2 text-chrome-ink no-underline hover:bg-chrome-soft">
                  <span className={cx("niche-icon", done && "niche-lit")}>
                    {done ? <Check aria-hidden className="size-5 text-chrome dark:text-on-accent" strokeWidth={2.4} /> : <Icon aria-hidden className="size-5" strokeWidth={1.6} />}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className={cx("block font-semibold", done && "text-chrome-muted")}>{label}</span>
                    {done ? <span className="text-sm text-chrome-muted">{t("home.missions.done")}</span> : <Reasons reasons={item.reasons.slice(0, 1)} open className="[&_ul]:text-chrome-muted" />}
                  </span>
                  <span className="num text-sm text-chrome-muted">{t("common.of", { done: item.progress, total: item.target })}</span>
                </Go>
              </li>
            );
          })}
        </ul>
      ) : (
        <p className="relative text-chrome-muted">{t("home.missions.empty")}</p>
      )}
      {missions.items.length && !open.length ? <p className="relative mt-3 border-t border-chrome-soft pt-3 text-sm text-chrome-muted">{t("home.missions.allDone")}</p> : null}
    </Panel>
  );
}

function Today({ plan, className }: { plan: Schemas["PlanItemView"][]; className: string }) {
  const { t } = useTranslation();
  const title = useTitle();
  const format = useFormat();
  return (
    <Panel className={className} title={t("home.plan.title")} action={<Go to="/plan" className="tap inline-flex items-center text-sm font-semibold text-action-ink">{t("home.plan.open")}</Go>}>
      {plan.length ? (
        <ol className="grid">
          {plan.slice(0, 5).map((item) => (
            <li key={item.id} className="grid grid-cols-[4.6rem_1rem_minmax(0,1fr)] gap-x-2 pb-3.5 last:pb-0">
              <time className="num pt-0.5 text-sm text-muted">{format.clock(item.start_minute)}</time>
              <span aria-hidden className="relative mt-2 before:absolute before:start-0 before:size-2.5 before:rounded-full before:border-2 before:border-accent before:bg-surface after:absolute after:start-1 after:top-3 after:-bottom-6 after:w-0.5 after:bg-line [li:last-child>&]:after:hidden" />
              <span className={cx(item.status !== "planned" && "text-muted line-through")}>
                <span className="block leading-snug font-semibold">{title(item.concept_title) || title(item.subject_title) || t(`home.plan.kind.${item.kind}`)}</span>
                <span className="text-sm text-muted">{t(`home.plan.kind.${item.kind}`)}، {format.duration(item.minutes)}</span>
              </span>
            </li>
          ))}
        </ol>
      ) : (
        <Empty compact title={t("home.plan.empty")} action={<ButtonLink to="/plan" size="sm">{t("home.plan.make")}</ButtonLink>} />
      )}
    </Panel>
  );
}

function Memory({ due }: { due: number }) {
  const { t } = useTranslation();
  const format = useFormat();
  return (
    <Panel title={t("home.reviews.title")}>
      {due ? (
        <>
          <p className="flex items-baseline gap-2.5">
            <span className="num text-3xl font-light">{format.number(due)}</span>
            <span className="text-muted">{t("home.reviews.due")}</span>
          </p>
          <ButtonLink to="/memory/review" tone="primary" className="mt-3 w-full">{t("home.reviews.start")}</ButtonLink>
        </>
      ) : (
        <>
          <p className="text-muted">{t("home.reviews.none")}</p>
          <ButtonLink to="/memory" className="mt-3 w-full">{t("home.reviews.open")}</ButtonLink>
        </>
      )}
    </Panel>
  );
}

function Countdowns({ exams }: { exams: Schemas["Countdown"][] }) {
  const { t } = useTranslation();
  const title = useTitle();
  const format = useFormat();
  return (
    <Panel title={t("home.exams.title")}>
      {exams.length ? (
        <ul className="grid gap-2.5">
          {exams.slice(0, 3).map((item) => (
            <li key={item.subject_id}>
              <Go to={`/exams/rescue/${item.subject_id}`} className="block rounded-xs text-text no-underline hover:text-action-ink">
                <span className="block leading-snug font-semibold">{title(item.title)}</span>
                <span className="text-sm text-muted">
                  {item.days ? t("home.exams.left", { days: t("common.unit.days", { count: item.days }) }) : t("home.exams.today")}، {format.date(item.exam_on, { day: "numeric", month: "long" })}
                </span>
              </Go>
            </li>
          ))}
        </ul>
      ) : (
        <>
          <p className="text-sm text-muted">{t("home.exams.none")}</p>
          <ButtonLink to="/plan/exam-dates" className="mt-3 w-full">{t("home.exams.set")}</ButtonLink>
        </>
      )}
    </Panel>
  );
}

function Asked({ items, className }: { items: Schemas["MyAssignment"][]; className: string }) {
  const { t } = useTranslation();
  const title = useTitle();
  const format = useFormat();
  return (
    <Panel className={className} title={t("home.assignments.title")} action={<Go to="/classes" className="tap inline-flex items-center text-sm font-semibold text-action-ink">{t("home.assignments.open")}</Go>}>
      <ul className="grid gap-x-8 gap-y-4 md:grid-cols-2 xl:grid-cols-3">
        {items.map((item) => (
          <li key={item.id} className="border-s-2 border-accent ps-4">
            <p className="font-semibold">{item.title}</p>
            <p className="text-sm text-muted">{title(item.subject_title)}، {t("home.assignments.progress", { done: item.progress, total: item.target })}</p>
            <p className={cx("text-sm", item.late ? "font-semibold text-bad" : "text-muted")}>{item.late ? t("home.assignments.late") : t("home.assignments.due", { when: format.relative(item.due_at) })}</p>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

function Advice({ items, className }: { items: Schemas["Recommendation"][]; className: string }) {
  const { t } = useTranslation();
  const say = useAdvice();
  const decide = useAction((item: Schemas["Recommendation"]) => ok(api.POST("/api/v1/cortex/decisions", { body: { code: item.code, engine: item.engine, decision: "snoozed" } })), { done: t("home.advice.laterDone") });
  return (
    <Panel className={className} title={t("home.advice.title")} action={<Go to="/cortex" className="tap inline-flex items-center text-sm font-semibold text-action-ink">{t("home.advice.open")}</Go>}>
      {items.length ? (
        <ul className="divide-y divide-line">
          {items.slice(0, 4).map((item) => (
            <li key={item.code} className="grid gap-x-6 gap-y-1 py-3.5 first:pt-0 last:pb-0 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-center">
              <div>
                <p className="font-semibold">{say(item)}</p>
                <Reasons
                  reasons={item.reasons}
                  note={`${t("reasons.evidence", { count: item.evidence_count })}، ${t("reasons.sure", { level: t(`common.level.${item.confidence}`) })}`}
                />
              </div>
              <div className="flex gap-2">
                <ButtonLink to={advicePath(item.kind, item.target)} size="sm">{t("common.do.start")}</ButtonLink>
                <Button tone="plain" size="sm" disabled={decide.isPending} onClick={() => decide.mutate(item)}>{t("home.advice.later")}</Button>
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <Empty compact title={t("home.advice.none")} />
      )}
    </Panel>
  );
}

function Week({ home, className }: { home: Student; className: string }) {
  const { t } = useTranslation();
  const format = useFormat();
  return (
    <Panel className={className} title={t("home.week.title")}>
      <Bars
        title={t("home.week.title")}
        unit={t("home.week.answers")}
        empty={<Empty compact title={t("home.week.empty")} />}
        bars={home.week.map((day) => ({
          key: day.on,
          label: format.date(day.on, { weekday: "short" }),
          name: format.day(day.on),
          value: day.answers,
          shown: format.number(day.answers),
          strong: day.on === home.today,
          ...(day.answers && { detail: t("home.week.right", { share: format.share(day.correct / day.answers) }) }),
        }))}
      />
      <p className="mt-2 border-t border-line pt-3 text-sm text-muted">{t("home.week.total", { duration: format.duration(home.week_minutes) })}</p>
    </Panel>
  );
}

function Latest({ home, className }: { home: Student; className: string }) {
  const { t } = useTranslation();
  const format = useFormat();
  const name = useAchievementTitle();
  return (
    <Panel tone="bare" className={cx("pt-2", className)} title={t("home.achievements.title")} action={<Go to="/achievements" className="tap inline-flex items-center text-sm font-semibold text-action-ink">{t("home.achievements.open")}</Go>}>
      {home.achievements.length ? (
        <ul className="scroll-row gap-6 pb-2">
          {home.achievements.map((item) => (
            <li key={item.id} className="flex w-64 items-center gap-3.5">
              <Seal kind={item.kind} className="size-16" />
              <span>
                <span className="block leading-snug font-semibold">{name(item)}</span>
                <span className="text-sm text-muted">{format.relative(item.earned_at)}</span>
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-muted">{t("home.achievements.empty")}</p>
      )}
    </Panel>
  );
}
