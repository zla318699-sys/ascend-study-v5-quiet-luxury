import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { api, ok, type Schemas } from "@/api/client";
import { useAction } from "@/api/query";
import { labPath, studyPath } from "@/app/paths";
import { Button, Go } from "@/ds/button";
import { Choices, Field, Textarea } from "@/ds/field";
import { Reasons } from "@/ds/reasons";

type Mistake = Schemas["MistakeView"];
type Kind = NonNullable<Mistake["confirmed_kind"]>;
type Remedy = Mistake["remedy"][number];

const KINDS: readonly Kind[] = ["forgetting", "confusion", "misunderstanding", "application", "phrasing", "prerequisite", "interpretation", "recurrence"];

/**
 * Suspicions with their evidence, and the learner has the last word: no remedy appears before they confirm.
 * `inSession` keeps links out, so that a running session is not left by accident.
 */
export function MistakeDna({ mistake, inSession }: { mistake: Mistake; inSession?: boolean }) {
  const { t } = useTranslation();
  const id = useId();
  const [saved, setSaved] = useState<Mistake | null>(null);
  const shown = saved && saved.updated_at >= mistake.updated_at ? saved : mistake;
  const [kind, setKind] = useState<Kind | "other" | null>(null);
  const [note, setNote] = useState("");
  const confirm = useAction(
    (body: Schemas["MistakeConfirmation"]) => ok(api.POST("/api/v1/mistakes/{mistake_id}/confirm", { params: { path: { mistake_id: mistake.id } }, body })),
    { done: t("mistake.confirmed_done"), then: setSaved, keep: inSession ?? false },
  );
  if (shown.confirmed_kind)
    return (
      <section aria-labelledby={id} className="grid gap-3">
        <h3 id={id} className="text-lg">{t("mistake.remedyTitle")}: {t(`mistake.kind.${shown.confirmed_kind}`)}</h3>
        <ol className="grid list-decimal gap-1.5 ps-6 marker:text-accent-ink">
          {shown.remedy.map((step) => <li key={step}><RemedyStep step={step} mistake={shown} plain={inSession ?? false} /></li>)}
        </ol>
        {shown.learner_note ? <p dir="auto" className="border-s-3 border-accent ps-4 text-sm text-muted">{shown.learner_note}</p> : null}
      </section>
    );
  const suspected = shown.suspects.map((item) => item.kind);
  const others = KINDS.filter((item) => !suspected.includes(item));
  const [other, setOther] = [kind && kind !== "other" && others.includes(kind), kind === "other"];
  return (
    <section aria-labelledby={id} className="grid gap-4">
      <div>
        <h3 id={id} className="text-lg">{t("mistake.title")}</h3>
        <p className="text-sm text-muted">{t("mistake.body")}</p>
      </div>
      <div className="grid gap-2.5">
        <Choices
          silent look="stack" legend={t("mistake.title")} value={other ? "other" : kind}
          options={[
            ...shown.suspects.map((item) => ({ value: item.kind as Kind | "other", label: t(`mistake.kind.${item.kind}`) })),
            { value: "other" as const, label: t("mistake.other") },
          ]}
          onChange={setKind}
        />
        {kind && suspected.includes(kind as Kind) ? <Reasons open reasons={shown.suspects.find((item) => item.kind === kind)?.reasons ?? []} className="ps-2" /> : null}
        {other || setOther ? (
          <Choices look="row" silent legend={t("mistake.other")} value={kind} options={others.map((item) => ({ value: item, label: t(`mistake.kind.${item}`) }))} onChange={setKind} />
        ) : null}
      </div>
      <Field label={t("mistake.note")} optional hint={t("mistake.noteHint")}>
        <Textarea rows={2} maxLength={1000} value={note} onChange={(event) => setNote(event.target.value)} />
      </Field>
      <div>
        <Button
          tone="primary" busy={confirm.isPending} disabled={!kind || kind === "other"}
          onClick={() => kind && kind !== "other" && confirm.mutate({ kind, note: note.trim() || null })}
        >
          {t("mistake.confirm")}
        </Button>
      </div>
    </section>
  );
}

/** Each step of a remedy opens the place where it is done. */
function RemedyStep({ step, mistake, plain }: { step: Remedy; mistake: Mistake; plain: boolean }) {
  const { t } = useTranslation();
  const text = t(`mistake.remedy.${step}`);
  const concept = mistake.concept_id;
  const { payload } = mistake.question;
  const to: Partial<Record<Remedy, string>> = {
    recall_now: `/practice?concept=${concept}`,
    retest: `/practice?concept=${concept}`,
    mixed_practice: `/practice?subject=${mistake.subject_id}`,
    mnemonic: `/concepts/${concept}?variant=mnemonic`,
    alternate_explanation: `/concepts/${concept}?variant=alternate`,
    explain_in_own_words: `/concepts/${concept}?note=1`,
    worked_steps: `/concepts/${concept}?view=figure`,
    compare: `/concepts/${concept}?view=figure`,
    study_prerequisite: `/concepts/${concept}?view=links`,
    lab: payload.kind === "simulation" ? labPath(payload.lab_id, payload.scenario_id) : `/concepts/${concept}?view=lab`,
    review_sooner: studyPath(concept, { mode: "revision" }),
    ask_teacher: "/classes",
  };
  const path = plain ? undefined : to[step];
  return path ? <Go to={path} className="text-action-ink underline underline-offset-4">{text}</Go> : text;
}
