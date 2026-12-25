import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { BookOpenText, Check, ChevronLeft, ChevronRight, Coffee, FilePenLine, FlaskConical, History, Pin, Play, RefreshCw, Shuffle, type LucideIcon } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router";
import { api, ApiError, ok, type Schemas } from "@/api/client";
import { examDatesQuery, subjectsQuery } from "@/api/queries";
import { useAction } from "@/api/query";
import { studyPath } from "@/app/paths";
import { Button, ButtonLink, IconButton } from "@/ds/button";
import { cx } from "@/ds/cx";
import { Dialog } from "@/ds/dialog";
import { Choices, Field, Input, RangeInput } from "@/ds/field";
import { Empty, Loaded, Notice, Page, Skeleton, useErrorText } from "@/ds/layout";
import { Reasons } from "@/ds/reasons";
import { useFormat, useTitle } from "@/i18n/format";
import { addDays, addMonths, fromClock, monthGrid, toClock, WEEK } from "./week";

type Item = Schemas["PlanItemView"];
type Day = Schemas["PlanDay"];
const VIEWS = ["today", "week", "month"] as const;
export const KIND: Record<Item["kind"], { icon: LucideIcon; tone: string }> = {
  learn: { icon: BookOpenText, tone: "border-s-action" },
  review: { icon: History, tone: "border-s-accent" },
  practice: { icon: Shuffle, tone: "border-s-chart-2" },
  exam: { icon: FilePenLine, tone: "border-s-bad" },
  lab: { icon: FlaskConical, tone: "border-s-chart-3" },
  break: { icon: Coffee, tone: "border-s-line" },
};

const planQuery = (start: string | undefined, days: number) => ({
  queryKey: ["plan", start ?? "today", days],
  queryFn: ({ signal }: { signal: AbortSignal }) => ok(api.GET("/api/v1/plan", { signal, params: { query: { days, ...(start && { start }) } } })),
  placeholderData: keepPreviousData,
});

export function Component() {
  const { t } = useTranslation();
  const format = useFormat();
  const [params, setParams] = useSearchParams();
  const view = VIEWS.find((item) => item === params.get("view")) ?? "today";
  const day = params.get("day") ?? undefined;
  const [over, setOver] = useState(0);
  const set = (next: Record<string, string | undefined>) =>
    setParams(Object.fromEntries(Object.entries({ view: view === "today" ? undefined : view, day, ...next }).filter((pair): pair is [string, string] => Boolean(pair[1]))), { replace: true });
  const rebuild = useAction(() => ok(api.POST("/api/v1/plan", { body: { days: 7 } })), { done: t("plan.rebuilt"), then: (plan) => setOver(plan.overload_minutes) });
  return (
    <Page
      title={t("plan.title")} lead={t("plan.lead")}
      actions={
        <>
          <ButtonLink to="/plan/exam-dates">{t("plan.dates")}</ButtonLink>
          <ButtonLink to="/plan/availability">{t("plan.availability")}</ButtonLink>
          <Button tone="primary" icon={RefreshCw} busy={rebuild.isPending} onClick={() => rebuild.mutate()}>{t("plan.rebuild")}</Button>
        </>
      }
    >
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <Choices silent legend={t("plan.title")} value={view} onChange={(next) => set({ view: next === "today" ? undefined : next })} options={VIEWS.map((item) => ({ value: item, label: t(`plan.view.${item}`) }))} />
        {day ? <Button tone="plain" size="sm" onClick={() => set({ day: undefined })}>{t("plan.goToday")}</Button> : null}
      </div>
      {over ? <div className="mb-6"><Notice tone="warn">{t("plan.overload", { duration: format.duration(over) })}</Notice></div> : null}
      {view === "today" ? <DayView day={day} onDay={(next) => set({ day: next })} /> : view === "week" ? <WeekView start={day} onStart={(next) => set({ day: next })} /> : <MonthView day={day} onDay={(next) => set({ day: next })} onOpen={(next) => setParams({ day: next })} />}
    </Page>
  );
}

function Turn({ label, onBack, onNext }: { label: string; onBack: () => void; onNext: () => void }) {
  const { t } = useTranslation();
  return (
    <div className="mb-4 flex items-center gap-1">
      <IconButton icon={ChevronRight} className="ltr:-scale-x-100" label={t("plan.previous")} onClick={onBack} />
      <h2 aria-live="polite" className="min-w-52 text-center text-lg">{label}</h2>
      <IconButton icon={ChevronLeft} className="ltr:-scale-x-100" label={t("plan.next")} onClick={onNext} />
    </div>
  );
}

function NeedsHours() {
  const { t } = useTranslation();
  return <Empty title={t("plan.needs")} body={t("plan.needsBody")} action={<ButtonLink tone="primary" to="/plan/availability">{t("plan.needsGo")}</ButtonLink>} />;
}

function DayView({ day, onDay }: { day: string | undefined; onDay: (day: string) => void }) {
  const { t } = useTranslation();
  const format = useFormat();
  const query = useQuery(planQuery(day, 1));
  return (
    <Loaded query={query} skeleton={<Skeleton className="h-96" />}>
      {(data) => {
        const here = data.days[0];
        if (!here) return null;
        return (
          <>
            <Turn label={`${format.day(here.on)}`} onBack={() => onDay(addDays(here.on, -1))} onNext={() => onDay(addDays(here.on, 1))} />
            {here.study_minutes ? <p className="mb-5 text-sm text-muted">{t("plan.total", { duration: format.duration(here.study_minutes) })}</p> : null}
            {here.items.length ? <ol className="grid max-w-4xl">{here.items.map((item) => <Slot key={item.id} item={item} today={data.today} />)}</ol>
              : data.needs_availability ? <NeedsHours /> : <Empty title={t("plan.empty")} body={t("plan.emptyBody")} />}
          </>
        );
      }}
    </Loaded>
  );
}

function pathOf(item: Item): string | null {
  switch (item.kind) {
    case "learn": return item.concept_id ? studyPath(item.concept_id) : "/study";
    case "review": return "/memory/review";
    case "practice": return `/practice?${new URLSearchParams({ ...(item.subject_id && { subject: item.subject_id }), ...(item.concept_id && { concept: item.concept_id }) })}`;
    case "exam": return item.subject_id ? `/exams?subject=${item.subject_id}` : "/exams";
    case "lab": return item.concept_id ? `/concepts/${item.concept_id}` : "/labs";
    case "break": return null;
  }
}

function useItemName(): (item: Item) => string {
  const { t } = useTranslation();
  const title = useTitle();
  return (item) => title(item.concept_title) || title(item.subject_title) || t(`plan.kind.${item.kind}`);
}

function useUpdate(done?: string) {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const update = useAction(({ id, ...body }: Schemas["PlanItemUpdate"] & { id: string }) => ok(api.PATCH("/api/v1/plan/items/{item_id}", { params: { path: { item_id: id } }, body })), { ...(done && { done }), quiet: Boolean(done) });
  const problem = update.error ? (update.error instanceof ApiError && update.error.code === "schedule_conflict" ? t("plan.conflict") : errorText(update.error)) : null;
  return { update, problem };
}

function Slot({ item, today }: { item: Item; today: string }) {
  const { t } = useTranslation();
  const format = useFormat();
  const name = useItemName();
  const { update } = useUpdate();
  const [moving, setMoving] = useState(false);
  const look = KIND[item.kind];
  const path = pathOf(item);
  const rest = item.kind === "break";
  const open = item.status === "planned";
  return (
    <li className="grid grid-cols-[4.6rem_1.25rem_minmax(0,1fr)] gap-x-2 sm:grid-cols-[6rem_1.5rem_minmax(0,1fr)]">
      <time className="num pt-4 text-sm text-muted">{format.clock(item.start_minute)}</time>
      <span aria-hidden className="relative">
        <span className="absolute inset-y-0 start-1/2 w-0.5 bg-line rtl:translate-x-1/2 ltr:-translate-x-1/2" />
        <span className={cx("absolute start-1/2 top-5 size-3.5 rounded-full border-2 rtl:translate-x-1/2 ltr:-translate-x-1/2", item.status === "done" ? "border-good bg-good" : rest ? "border-line bg-canvas" : "border-accent bg-surface")} />
      </span>
      {rest ? <p className="py-3.5 text-sm text-muted">{t("plan.kind.break")}، {format.duration(item.minutes)}</p> : (
        <div className={cx("paper mb-3 flex flex-wrap items-center gap-x-5 gap-y-3 rounded-card border-s-4 p-4 sm:p-5", look.tone, !open && "bg-sunken shadow-none")}>
          <look.icon aria-hidden className="size-6 text-muted" strokeWidth={1.5} />
          <div className="min-w-0 flex-1 basis-48">
            <p className={cx("leading-snug font-semibold", item.status === "done" && "line-through decoration-good")}>{name(item)}</p>
            <p className="flex flex-wrap items-center gap-x-2 text-sm text-muted">
              {t(`plan.kind.${item.kind}`)}، {format.duration(item.minutes)}
              {item.status === "skipped" ? <span>، {t("plan.skipped")}</span> : null}
              {item.pinned ? <span className="inline-flex items-center gap-1"><Pin aria-hidden className="size-3.5" />{t("plan.pinned")}</span> : null}
            </p>
            {open ? <Reasons reasons={item.reasons} /> : null}
          </div>
          <div className="flex flex-wrap items-center gap-1">
            {open && path ? <ButtonLink size="sm" tone={item.plan_on === today ? "primary" : "quiet"} icon={Play} to={path}>{t("plan.start")}</ButtonLink> : null}
            {open ? (
              <>
                <Button size="sm" tone="plain" icon={Check} disabled={update.isPending} onClick={() => update.mutate({ id: item.id, status: "done" })}>{t("plan.done")}</Button>
                <Button size="sm" tone="plain" onClick={() => setMoving(true)}>{t("plan.move")}</Button>
                <Button size="sm" tone="plain" disabled={update.isPending} onClick={() => update.mutate({ id: item.id, status: "skipped" })}>{t("plan.skip")}</Button>
              </>
            ) : <Button size="sm" tone="plain" disabled={update.isPending} onClick={() => update.mutate({ id: item.id, status: "planned" })}>{t("plan.undo")}</Button>}
          </div>
        </div>
      )}
      {moving ? <Move item={item} today={today} onClose={() => setMoving(false)} /> : null}
    </li>
  );
}

function Move({ item, today, onClose }: { item: Item; today: string; onClose: () => void }) {
  const { t } = useTranslation();
  const format = useFormat();
  const name = useItemName();
  const { update, problem } = useUpdate(t("plan.moved"));
  const [form, setForm] = useState({ day: item.plan_on, time: toClock(item.start_minute), minutes: item.minutes });
  return (
    <Dialog
      open onClose={onClose} title={t("plan.moveTitle", { title: name(item) })}
      footer={
        <>
          {item.pinned ? <Button tone="plain" className="me-auto" onClick={() => update.mutate({ id: item.id, pinned: false }, { onSuccess: onClose })}>{t("plan.unpin")}</Button> : null}
          <Button onClick={onClose}>{t("common.do.cancel")}</Button>
          <Button tone="primary" busy={update.isPending} disabled={!form.day || !form.time} onClick={() => update.mutate({ id: item.id, plan_on: form.day, start_minute: fromClock(form.time), minutes: form.minutes }, { onSuccess: onClose })}>{t("plan.move")}</Button>
        </>
      }
    >
      <div className="grid gap-5">
        <div className="grid gap-5 sm:grid-cols-2">
          <Field label={t("plan.day")}><Input type="date" min={today} value={form.day} onChange={(event) => setForm({ ...form, day: event.target.value })} /></Field>
          <Field label={t("plan.time")}><Input type="time" step={300} value={form.time} onChange={(event) => setForm({ ...form, time: event.target.value })} /></Field>
        </div>
        <RangeInput label={t("plan.minutes")} min={5} max={120} step={5} value={form.minutes} onChange={(minutes) => setForm({ ...form, minutes })} show={format.duration(form.minutes)} />
        {problem ? <p role="alert" className="text-sm text-bad">{problem}</p> : null}
      </div>
    </Dialog>
  );
}

function WeekView({ start, onStart }: { start: string | undefined; onStart: (day: string) => void }) {
  const { t } = useTranslation();
  const format = useFormat();
  const query = useQuery(planQuery(start, 7));
  const { update, problem } = useUpdate(t("plan.moved"));
  const [over, setOver] = useState<string | null>(null);
  return (
    <Loaded query={query} skeleton={<Skeleton className="h-96" />}>
      {(data) => {
        const first = data.days[0]?.on ?? data.today;
        const last = data.days.at(-1)?.on ?? first;
        if (data.needs_availability && !data.days.some((day) => day.items.length)) return <NeedsHours />;
        return (
          <>
            <Turn label={`${format.date(first, { day: "numeric", month: "long" })}، ${format.date(last, { day: "numeric", month: "long" })}`} onBack={() => onStart(addDays(first, -7))} onNext={() => onStart(addDays(first, 7))} />
            {problem ? <p role="alert" className="mb-3 text-sm text-bad">{problem}</p> : null}
            <ol className="grid gap-3 md:grid-cols-2 xl:grid-cols-7">
              {data.days.map((day) => (
                <li
                  key={day.on}
                  onDragOver={(event) => { if (day.on >= data.today) { event.preventDefault(); setOver(day.on); } }}
                  onDragLeave={() => setOver(null)}
                  onDrop={(event) => {
                    event.preventDefault();
                    setOver(null);
                    const id = event.dataTransfer.getData("text/plain");
                    if (id && !day.items.some((item) => item.id === id)) update.mutate({ id, plan_on: day.on });
                  }}
                  className={cx("rounded-card border p-3", day.on === data.today ? "border-accent bg-accent-soft/50" : "border-line bg-surface", over === day.on && "ring-2 ring-action")}
                >
                  <div className="mb-2.5 flex items-baseline justify-between gap-2 px-1">
                    <h3 className="text-sm">{format.date(day.on, { weekday: "long", day: "numeric" })}</h3>
                    <span className="text-xs text-muted">{day.study_minutes ? format.duration(day.study_minutes) : ""}</span>
                  </div>
                  <ul className="grid gap-2">{day.items.filter((item) => item.kind !== "break").map((item) => <Card key={item.id} item={item} today={data.today} />)}</ul>
                  {day.items.length ? null : <p className="px-1 pb-2 text-sm text-muted">{t("plan.empty")}</p>}
                </li>
              ))}
            </ol>
            <p className="mt-3 hidden text-sm text-muted xl:block">{t("plan.drag")}</p>
          </>
        );
      }}
    </Loaded>
  );
}

function Card({ item, today }: { item: Item; today: string }) {
  const { t } = useTranslation();
  const format = useFormat();
  const name = useItemName();
  const [moving, setMoving] = useState(false);
  const look = KIND[item.kind];
  const open = item.status === "planned" && item.plan_on >= today;
  return (
    <li>
      <button
        type="button" disabled={!open} draggable={open} onDragStart={(event) => event.dataTransfer.setData("text/plain", item.id)} onClick={() => setMoving(true)}
        aria-label={`${name(item)}، ${t(`plan.kind.${item.kind}`)}، ${format.clock(item.start_minute)}، ${format.duration(item.minutes)}${open ? `. ${t("plan.move")}` : ""}`}
        className={cx("block w-full rounded-control border border-s-4 border-line bg-raised px-3 py-2.5 text-start", look.tone, open ? "cursor-grab hover:shadow-lift" : "bg-sunken")}
      >
        <span className="num block text-xs text-muted">{format.clock(item.start_minute)}، {format.duration(item.minutes)}</span>
        <span className={cx("mt-0.5 block text-sm leading-snug font-semibold", item.status === "done" && "line-through decoration-good")}>{name(item)}</span>
        <span className="flex items-center gap-1 text-xs text-muted">{item.pinned ? <Pin aria-hidden className="size-3" /> : null}{t(`plan.kind.${item.kind}`)}</span>
      </button>
      {moving ? <Move item={item} today={today} onClose={() => setMoving(false)} /> : null}
    </li>
  );
}

function MonthView({ day, onDay, onOpen }: { day: string | undefined; onDay: (day: string) => void; onOpen: (day: string) => void }) {
  const { t } = useTranslation();
  const title = useTitle();
  const format = useFormat();
  const now = useQuery(planQuery(undefined, 1));
  const today = now.data?.today;
  const shown = day ?? today;
  const grid = shown ? monthGrid(shown) : [];
  // The server gives at most a month at a time; six weeks are two reads.
  const [first, second] = [grid[0], grid[21]];
  const halves = [useQuery({ ...planQuery(first, 21), enabled: Boolean(first) }), useQuery({ ...planQuery(second, 21), enabled: Boolean(second) })];
  const exams = useQuery(examDatesQuery);
  const subjects = useQuery(subjectsQuery);
  const days = new Map<string, Day>(halves.flatMap((query) => query.data?.days.map((item) => [item.on, item] as const) ?? []));
  if (!shown || !today) return <Skeleton className="h-[34rem]" />;
  const month = shown.slice(0, 7);
  const busiest = Math.max(60, ...[...days.values()].map((item) => item.study_minutes));
  return (
    <>
      <Turn label={format.date(shown, { month: "long", year: "numeric" })} onBack={() => onDay(addMonths(shown, -1))} onNext={() => onDay(addMonths(shown, 1))} />
      <table className="w-full table-fixed border-separate border-spacing-1">
        <thead><tr>{WEEK.map((weekday) => <th key={weekday} scope="col" className="pb-1 text-center text-xs font-normal text-muted"><span className="hidden sm:inline">{t(`common.day.${String(weekday) as "0"}`)}</span><span className="sm:hidden">{t(`common.dayShort.${String(weekday) as "0"}`)}</span></th>)}</tr></thead>
        <tbody>
          {Array.from({ length: 6 }, (_, row) => (
            <tr key={row}>
              {grid.slice(row * 7, row * 7 + 7).map((on) => {
                const minutes = days.get(on)?.study_minutes ?? 0;
                const here = exams.data?.items.filter((item) => item.exam_on === on) ?? [];
                const names = here.map((item) => title(subjects.data?.items.find((subject) => subject.id === item.subject_id)?.title));
                return (
                  <td key={on} className="p-0 align-top">
                    <button
                      type="button" onClick={() => onOpen(on)} aria-current={on === today ? "date" : undefined}
                      aria-label={[t("plan.dayLabel", { day: format.day(on), duration: format.duration(minutes) }), ...names.map((name) => t("plan.exam", { title: name }))].join(". ")}
                      className={cx("flex min-h-16 w-full flex-col items-stretch gap-1 rounded-control border p-1.5 text-start sm:min-h-24 sm:p-2.5", on === today ? "border-accent bg-accent-soft" : "border-line bg-surface hover:border-edge", !on.startsWith(month) && "border-transparent bg-transparent text-muted")}
                    >
                      <span className={cx("num text-sm", on === today && "font-semibold")}>{format.number(Number(on.slice(8)))}</span>
                      {names.map((name) => <span key={name} className="truncate rounded-xs bg-bad-soft px-1 text-xs font-semibold text-bad"><span className="hidden sm:inline">{t("plan.exam", { title: name })}</span><FilePenLine aria-hidden className="size-4 sm:hidden" /></span>)}
                      {minutes ? <span className="mt-auto h-1.5 rounded-full bg-chart-1" style={{ inlineSize: `${Math.max(12, (minutes / busiest) * 100)}%` }} /> : null}
                    </button>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

