import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router";
import { api, ApiError, ok, type Schemas } from "@/api/client";
import { useAction } from "@/api/query";
import { Button, Go } from "@/ds/button";
import { Choices, RangeInput } from "@/ds/field";
import { Page, Panel, useErrorText } from "@/ds/layout";
import { SubjectSelect } from "@/features/shared/pick";
import { useFormat } from "@/i18n/format";
import { Enter } from "./Exams";

type Focus = "balanced" | "weak" | "adaptive";

export function Component() {
  const { t } = useTranslation();
  const format = useFormat();
  const errorText = useErrorText();
  const [params] = useSearchParams();
  const [form, setForm] = useState({ subject: params.get("subject") ?? "", focus: "balanced" as Focus, count: 10, minutes: 20 });
  const [made, setMade] = useState<Schemas["ExamView"] | null>(null);
  const create = useAction((body: Schemas["CustomExam"]) => ok(api.POST("/api/v1/exams/custom", { body })), { quiet: true, done: t("newExam.ready"), then: setMade });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (form.subject) create.mutate({ subject_id: form.subject, focus: form.focus, question_count: form.count, minutes: form.minutes });
  };
  const few = create.error instanceof ApiError && create.error.code === "not_enough_questions";
  return (
    <Page title={t("newExam.title")} lead={t("newExam.lead")} width="text" eyebrow={<Go to="/exams" className="tap inline-flex items-center text-action-ink">{t("exams.title")}</Go>}>
      <Panel>
        <form onSubmit={submit} className="grid gap-7">
          <SubjectSelect label={t("exams.subject")} value={form.subject} onChange={(subject) => setForm({ ...form, subject })} />
          <Choices
            legend={t("newExam.focus")} look="cards" value={form.focus} onChange={(focus) => setForm({ ...form, focus })}
            options={(["balanced", "weak", "adaptive"] as const).map((item) => ({ value: item, label: t(`newExam.focusOf.${item}`), hint: t(`newExam.focusHelp.${item}`) }))}
          />
          <div className="grid gap-6 sm:grid-cols-2">
            <RangeInput label={t("newExam.questions")} min={3} max={30} value={form.count} onChange={(count) => setForm({ ...form, count })} show={t("common.unit.questions", { count: form.count })} />
            <RangeInput label={t("newExam.minutes")} min={5} max={180} step={5} value={form.minutes} onChange={(minutes) => setForm({ ...form, minutes })} show={format.duration(form.minutes)} />
          </div>
          <p className="text-sm text-muted">{t("newExam.pace", { duration: t("common.unit.seconds", { count: Math.round((form.minutes * 60) / form.count) }) })}</p>
          {create.error ? <p role="alert" className="text-bad">{few ? t("newExam.tooFew") : errorText(create.error)}</p> : null}
          <div><Button type="submit" tone="primary" size="lg" busy={create.isPending} disabled={!form.subject}>{t("newExam.create")}</Button></div>
        </form>
      </Panel>
      {made ? <Enter exam={made} onClose={() => setMade(null)} /> : null}
    </Page>
  );
}
