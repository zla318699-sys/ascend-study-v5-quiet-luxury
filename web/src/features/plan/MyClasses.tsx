import { useQuery } from "@tanstack/react-query";
import { Check } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { Schemas } from "@/api/client";
import { studiesQuery } from "@/api/queries";
import { labPath, studyPath } from "@/app/paths";
import { ButtonLink } from "@/ds/button";
import { Chip, Empty, Loaded, Page, Skeleton } from "@/ds/layout";
import { Meter } from "@/ds/mastery";
import { useFormat, useTitle } from "@/i18n/format";
import { Timetable } from "./Timetable";

type Asked = Schemas["MyAssignment"];

export const askedPath = (item: Asked): string =>
  item.kind === "lab" ? labPath(item.lab_id) : item.kind === "exam" ? `/exams?open=${item.exam_id}` : item.concept_id ? studyPath(item.concept_id) : "/study";

export function Component() {
  const { t } = useTranslation();
  const title = useTitle();
  const query = useQuery(studiesQuery);
  return (
    <Page title={t("classes.title")} lead={t("classes.lead")}>
      <Loaded query={query} skeleton={<Skeleton className="h-96" />}>
        {({ assignments, classes, schedule }) => classes.length ? (
          <div className="grid gap-11">
            <section>
              <h2 className="mb-3 text-xl">{t("classes.asked")}</h2>
              {assignments.length ? (
                <ul className="grid gap-4 lg:grid-cols-2">{[...assignments].sort((a, b) => Number(a.done) - Number(b.done) || a.due_at.localeCompare(b.due_at)).map((item) => <Task key={item.id} item={item} />)}</ul>
              ) : <p className="text-muted">{t("classes.nothing")}</p>}
            </section>
            <section>
              <h2 className="mb-3 text-xl">{t("classes.schedule")}</h2>
              {schedule.length ? <Timetable slots={schedule} /> : <p className="text-muted">{t("classes.noSchedule")}</p>}
            </section>
            <section>
              <h2 className="mb-3 text-xl">{t("classes.list")}</h2>
              <ul className="grid gap-x-10 sm:grid-cols-2 lg:grid-cols-3">
                {classes.map((item) => (
                  <li key={item.id} className="border-b border-line py-4">
                    <p className="font-semibold"><bdi>{item.name}</bdi></p>
                    <p className="text-sm text-muted">{title(item.subject_title)}، <bdi>{item.term}</bdi></p>
                    <p className="text-sm text-muted">{item.teacher_name ? t("classes.teacher", { name: item.teacher_name }) : t("classes.noTeacher")}</p>
                  </li>
                ))}
              </ul>
            </section>
          </div>
        ) : <Empty title={t("classes.none")} body={t("classes.noneBody")} action={<ButtonLink tone="primary" to="/study">{t("study.title")}</ButtonLink>} />}
      </Loaded>
    </Page>
  );
}

function Task({ item }: { item: Asked }) {
  const { t } = useTranslation();
  const title = useTitle();
  const format = useFormat();
  return (
    <li className="paper flex flex-col gap-3 rounded-card p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="text-lg leading-snug"><bdi>{item.title}</bdi></h3>
          <p className="text-sm text-muted">{title(item.subject_title)}، {t(`classes.kind.${item.kind}`)}</p>
        </div>
        {item.done ? <Chip tone="good" icon={Check}>{t("classes.done")}</Chip> : <Chip tone={item.late ? "bad" : "plain"}>{item.late ? t("classes.late") : t("classes.due", { when: format.relative(item.due_at) })}</Chip>}
      </div>
      {item.instructions ? <p dir="auto" className="whitespace-pre-line">{item.instructions}</p> : null}
      <div className="mt-auto flex items-center gap-4 pt-1">
        <Meter className="flex-1" tone={item.done ? "good" : "accent"} value={item.progress} max={item.target} label={item.title} show={t("classes.progress", { done: item.progress, total: item.target })} />
        <span className="num text-sm text-muted">{t("classes.progress", { done: item.progress, total: item.target })}</span>
        {item.done ? null : <ButtonLink size="sm" tone="primary" to={askedPath(item)}>{t(`classes.go.${item.kind}`)}</ButtonLink>}
      </div>
    </li>
  );
}
