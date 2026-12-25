import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { api, ok, type Schemas } from "@/api/client";
import { examDatesQuery, subjectsQuery } from "@/api/queries";
import { useAction } from "@/api/query";
import { Button, Go } from "@/ds/button";
import { Choices, Field, Input, useFieldError } from "@/ds/field";
import { Loaded, Page, Skeleton } from "@/ds/layout";
import { toDay, useFormat, useTitle } from "@/i18n/format";

type Level = "1" | "2" | "3";
type Row = { on: string; priority: Level };

export function Component() {
  const { t } = useTranslation();
  const dates = useQuery(examDatesQuery);
  return (
    <Page title={t("dates.title")} lead={t("dates.lead")} width="text" eyebrow={<Go to="/plan" className="tap inline-flex items-center text-action-ink">{t("plan.title")}</Go>}>
      <Loaded query={dates} skeleton={<Skeleton className="h-96" />}>{({ items }) => <Form key={dates.dataUpdatedAt} items={items} />}</Loaded>
    </Page>
  );
}

function Form({ items }: { items: Schemas["ExamDateView"][] }) {
  const { t } = useTranslation();
  const title = useTitle();
  const format = useFormat();
  const subjects = useQuery(subjectsQuery);
  const [rows, setRows] = useState<Record<string, Row>>(() => Object.fromEntries(items.map((item) => [item.subject_id, { on: item.exam_on, priority: String(item.priority ?? 2) as Level }])));
  const save = useAction((body: Schemas["ExamDates"]) => ok(api.PUT("/api/v1/exam-dates", { body })), { done: t("dates.saved") });
  const field = useFieldError(save.error);
  const set = (id: string, patch: Partial<Row>) => setRows({ ...rows, [id]: { ...(rows[id] ?? { on: "", priority: "2" }), ...patch } });
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate({ items: Object.entries(rows).filter(([, row]) => row.on).map(([subject_id, row]) => ({ subject_id, exam_on: row.on, priority: Number(row.priority) })) });
      }}
    >
      <ul className="divide-y divide-line">
        {subjects.data?.items.map((subject) => {
          const row = rows[subject.id];
          const name = title(subject.title);
          return (
            <li key={subject.id} className="grid gap-4 py-5 sm:grid-cols-[minmax(0,1fr)_12rem] sm:items-start">
              <div>
                <h2 className="text-lg">{name}</h2>
                <p className="text-sm text-muted">{row?.on ? format.relative(row.on) : t("exams.noDate")}</p>
                {row?.on ? (
                  <div className="mt-3"><Choices<Level> silent legend={`${t("dates.priority")}: ${name}`} value={row.priority} onChange={(priority) => set(subject.id, { priority })} options={(["1", "2", "3"] as const).map((level) => ({ value: level, label: t(`dates.level.${level}`) }))} /></div>
                ) : null}
              </div>
              <div className="grid justify-items-start gap-1">
                <Field label={t("dates.on", { title: name })} silent className="w-full"><Input type="date" min={toDay(new Date())} value={row?.on ?? ""} onChange={(event) => set(subject.id, { on: event.target.value })} /></Field>
                {row?.on ? <Button tone="plain" size="sm" className="-ms-3" onClick={() => set(subject.id, { on: "" })}>{t("dates.clear")}</Button> : null}
              </div>
            </li>
          );
        })}
      </ul>
      {field("items") ? <p role="alert" className="mt-3 text-sm text-bad">{field("items")}</p> : null}
      <Button type="submit" tone="primary" size="lg" className="mt-6" busy={save.isPending}>{t("dates.save")}</Button>
    </form>
  );
}
