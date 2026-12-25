import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { api, ok, type Schemas } from "@/api/client";
import { cortexQuery } from "@/api/queries";
import { useAction } from "@/api/query";
import { Button, Go } from "@/ds/button";
import { Choices, Field, Textarea } from "@/ds/field";
import { Loaded, Page, Panel, Skeleton } from "@/ds/layout";

type Profile = Required<Schemas["StrategyProfile"]>;

export function Component() {
  const { t } = useTranslation();
  const query = useQuery(cortexQuery);
  return (
    <Page title={t("strategy.title")} lead={t("strategy.lead")} width="text" eyebrow={<Go to="/cortex" className="tap inline-flex items-center text-action-ink">{t("cortex.title")}</Go>}>
      <Loaded query={query} skeleton={<Skeleton className="h-96" />}>
        {({ profile }) => <Form start={{ explanation: profile.explanation ?? "steps", challenge: profile.challenge ?? "steady", chunk: profile.chunk ?? "small", note: profile.note ?? "" }} />}
      </Loaded>
    </Page>
  );
}

function Form({ start }: { start: Profile }) {
  const { t } = useTranslation();
  const [form, setForm] = useState(start);
  const save = useAction((body: Profile) => ok(api.PUT("/api/v1/cortex/profile", { body })), { done: t("strategy.saved") });
  return (
    <Panel>
      <form className="grid gap-8" onSubmit={(event) => { event.preventDefault(); save.mutate({ ...form, note: form.note.trim() }); }}>
        <Choices
          look="stack" legend={t("strategy.explanation")} value={form.explanation} onChange={(explanation) => setForm({ ...form, explanation })}
          options={(["steps", "analogy", "visual", "practice"] as const).map((item) => ({ value: item, label: t(`strategy.explanationOf.${item}`), hint: t(`strategy.explanationHelp.${item}`) }))}
        />
        <Choices legend={t("strategy.challenge")} value={form.challenge} onChange={(challenge) => setForm({ ...form, challenge })} options={(["gentle", "steady", "hard"] as const).map((item) => ({ value: item, label: t(`strategy.challengeOf.${item}`) }))} />
        <Choices legend={t("strategy.chunk")} value={form.chunk} onChange={(chunk) => setForm({ ...form, chunk })} options={(["small", "medium", "large"] as const).map((item) => ({ value: item, label: t(`strategy.chunkOf.${item}`) }))} />
        <Field label={t("strategy.note")} optional hint={t("strategy.noteHint")}><Textarea rows={3} maxLength={500} value={form.note} onChange={(event) => setForm({ ...form, note: event.target.value })} /></Field>
        <div><Button type="submit" tone="primary" size="lg" busy={save.isPending}>{t("common.do.save")}</Button></div>
      </form>
    </Panel>
  );
}
