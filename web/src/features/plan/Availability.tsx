import { useQuery } from "@tanstack/react-query";
import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { api, ok, type Schemas } from "@/api/client";
import { queries, useAction } from "@/api/query";
import { Button, ButtonLink, Go } from "@/ds/button";
import { cx } from "@/ds/cx";
import { Dialog } from "@/ds/dialog";
import { Choices, Field, Input } from "@/ds/field";
import { Empty, Loaded, Page, Skeleton } from "@/ds/layout";
import { useFormat } from "@/i18n/format";
import { clash, fromClock, toClock, toSpans, WEEK, type Draft, type Span, type Weekday } from "./week";

const query = { queryKey: ["availability"], queryFn: ({ signal }: { signal: AbortSignal }) => ok(api.GET("/api/v1/availability", { signal })) };
const TONE: Record<Span["kind"], string> = {
  study: "bg-action text-on-action",
  work: "bg-chart-3 text-[#fff]",
  sleep: "bg-edge/35 text-text",
};
const FRESH: Draft = { kind: "study", energy: "medium", days: [5, 6, 0, 1, 2], from: 17 * 60, to: 20 * 60 };

export function Component() {
  const { t } = useTranslation();
  const saved = useQuery(query);
  return (
    <Page title={t("availability.title")} lead={t("availability.lead")} eyebrow={<Go to="/plan" className="tap inline-flex items-center text-action-ink">{t("plan.title")}</Go>}>
      <Loaded query={saved} skeleton={<Skeleton className="h-96" />}>{(data) => <Editor key={saved.dataUpdatedAt} start={data.spans} />}</Loaded>
    </Page>
  );
}

function Editor({ start }: { start: Span[] }) {
  const { t } = useTranslation();
  const format = useFormat();
  const [spans, setSpans] = useState(start);
  const [draft, setDraft] = useState<{ was: Span | null; form: Draft } | null>(null);
  const dirty = JSON.stringify(spans) !== JSON.stringify(start);
  const save = useAction((body: Schemas["Availability"]) => ok(api.PUT("/api/v1/availability", { body })), { done: t("availability.saved"), then: (data) => queries.setQueryData(query.queryKey, data) });
  const weekly = spans.filter((span) => span.kind === "study").reduce((sum, span) => sum + span.end_minute - span.start_minute, 0);
  const name = (span: Span) => t("availability.span", { kind: t(`availability.kind.${span.kind}`), day: t(`common.day.${String(span.weekday) as "0"}`), from: format.clock(span.start_minute), to: format.clock(span.end_minute) });
  return (
    <>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
        <ul className="flex flex-wrap gap-x-5 gap-y-1 text-sm">
          {(["study", "work", "sleep"] as const).map((kind) => <li key={kind} className="flex items-center gap-2"><span aria-hidden className={cx("size-4 rounded-xs", TONE[kind])} />{t(`availability.kind.${kind}`)}</li>)}
        </ul>
        <Button icon={Plus} onClick={() => setDraft({ was: null, form: FRESH })}>{t("availability.add")}</Button>
      </div>
      {spans.length ? null : <Empty compact title={t("availability.empty")} body={t("availability.emptyBody")} />}
      <div className="paper rounded-card p-4 sm:p-6">
        <div aria-hidden className="num mb-1 ms-16 flex justify-between text-xs text-muted sm:ms-24">
          {[0, 6, 12, 18, 24].map((hour) => <span key={hour} className="w-0 whitespace-nowrap first:w-auto last:w-auto">{format.clock(hour * 60)}</span>)}
        </div>
        <ul className="grid gap-2">
          {WEEK.map((weekday) => (
            <li key={weekday} className="grid grid-cols-[4rem_minmax(0,1fr)] items-center sm:grid-cols-[6rem_minmax(0,1fr)]">
              <span className="text-sm font-semibold">{t(`common.day.${String(weekday) as "0"}`)}</span>
              <div className="relative h-12 overflow-hidden rounded-control bg-sunken">
                {[25, 50, 75].map((mark) => <span key={mark} aria-hidden className="absolute inset-y-0 w-px bg-line" style={{ insetInlineStart: `${mark}%` }} />)}
                {spans.filter((span) => span.weekday === weekday).sort((a, b) => Number(a.kind === "study") - Number(b.kind === "study")).map((span) => (
                  <button
                    key={`${span.kind}${span.start_minute}`} type="button" aria-label={name(span)} title={name(span)}
                    onClick={() => setDraft({ was: span, form: { kind: span.kind, energy: span.energy ?? "medium", days: [weekday], from: span.start_minute, to: span.end_minute % 1440 } })}
                    className={cx("absolute inset-y-1 overflow-hidden rounded-xs px-1.5 text-xs font-semibold whitespace-nowrap hover:brightness-110", TONE[span.kind], span.kind === "study" && span.energy === "high" && "ring-2 ring-accent ring-inset")}
                    style={{ insetInlineStart: `${span.start_minute / 14.4}%`, inlineSize: `${(span.end_minute - span.start_minute) / 14.4}%` }}
                  >
                    {span.end_minute - span.start_minute >= 150 ? t(`availability.kind.${span.kind}`) : ""}
                  </button>
                ))}
              </div>
            </li>
          ))}
        </ul>
        <p className="mt-4 text-sm text-muted">{t("availability.weekly", { duration: format.duration(weekly) })}</p>
      </div>
      <div className="mt-6 flex flex-wrap items-center gap-4">
        <Button tone="primary" size="lg" busy={save.isPending} disabled={!dirty} onClick={() => save.mutate({ spans })}>{t("availability.save")}</Button>
        <ButtonLink to="/plan">{t("plan.title")}</ButtonLink>
        {dirty ? <p role="status" className="text-sm text-warn">{t("availability.unsaved")}</p> : null}
      </div>
      {draft ? (
        <SpanForm
          draft={draft} others={spans.filter((span) => span !== draft.was)} onClose={() => setDraft(null)}
          onSave={(next) => { setSpans([...spans.filter((span) => span !== draft.was), ...next]); setDraft(null); }}
          onRemove={() => { setSpans(spans.filter((span) => span !== draft.was)); setDraft(null); }}
        />
      ) : null}
    </>
  );
}

function SpanForm({ draft, others, onClose, onSave, onRemove }: {
  draft: { was: Span | null; form: Draft }; others: Span[]; onClose: () => void; onSave: (spans: Span[]) => void; onRemove: () => void;
}) {
  const { t } = useTranslation();
  const [form, setForm] = useState(draft.form);
  const next = toSpans(form);
  const same = form.from === form.to;
  const taken = same ? null : clash([...others, ...next]);
  const problem = same ? t("availability.zero") : !form.days.length ? t("availability.pickDay") : taken === null ? null : t("availability.overlap", { day: t(`common.day.${String(taken) as "0"}`) });
  const toggle = (day: Weekday) => setForm({ ...form, days: form.days.includes(day) ? form.days.filter((item) => item !== day) : [...form.days, day] });
  return (
    <Dialog
      open onClose={onClose} title={draft.was ? t("availability.edit") : t("availability.add")}
      footer={
        <>
          {draft.was ? <Button tone="danger" icon={Trash2} className="me-auto" onClick={onRemove}>{t("availability.remove")}</Button> : null}
          <Button onClick={onClose}>{t("common.do.cancel")}</Button>
          <Button tone="primary" disabled={Boolean(problem)} onClick={() => onSave(next)}>{draft.was ? t("common.do.edit") : t("common.do.add")}</Button>
        </>
      }
    >
      <div className="grid gap-6">
        <Choices legend={t("library.file.kind")} silent value={form.kind} onChange={(kind) => setForm({ ...form, kind })} options={(["study", "work", "sleep"] as const).map((kind) => ({ value: kind, label: t(`availability.kind.${kind}`) }))} />
        <fieldset>
          <legend className="mb-2 text-sm font-semibold">{t("availability.days")}</legend>
          <div className="flex flex-wrap gap-2">
            {WEEK.map((day) => (
              <label key={day} className={cx("tap relative grid cursor-pointer place-items-center rounded-full border px-3.5 text-sm font-semibold has-focus-visible:outline-[2.5px] has-focus-visible:outline-offset-2 has-focus-visible:outline-focus", form.days.includes(day) ? "border-action bg-action text-on-action" : "border-line bg-raised")}>
                <input type="checkbox" className="absolute size-px opacity-0" checked={form.days.includes(day)} onChange={() => toggle(day)} />
                {t(`common.dayShort.${String(day) as "0"}`)}
              </label>
            ))}
          </div>
        </fieldset>
        <div className="grid grid-cols-2 gap-5">
          <Field label={t("availability.from")}><Input type="time" step={300} value={toClock(form.from)} onChange={(event) => event.target.value && setForm({ ...form, from: fromClock(event.target.value) })} /></Field>
          <Field label={t("availability.to")}><Input type="time" step={300} value={toClock(form.to)} onChange={(event) => event.target.value && setForm({ ...form, to: fromClock(event.target.value) })} /></Field>
        </div>
        {form.to !== 0 && form.to < form.from ? <p className="text-sm text-muted">{t("availability.overnight")}</p> : null}
        {form.kind === "study" ? (
          <div>
            <Choices legend={t("availability.energyLabel")} value={form.energy} onChange={(energy) => setForm({ ...form, energy })} options={(["low", "medium", "high"] as const).map((energy) => ({ value: energy, label: t(`availability.energy.${energy}`) }))} />
            <p className="mt-2 text-sm text-muted">{t("availability.energyHint")}</p>
          </div>
        ) : null}
        {problem ? <p role="alert" className="text-sm text-bad">{problem}</p> : null}
      </div>
    </Dialog>
  );
}
