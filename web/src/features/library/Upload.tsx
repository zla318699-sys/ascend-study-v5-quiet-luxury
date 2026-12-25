import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { api, ApiError, ok, type Schemas } from "@/api/client";
import { useAction } from "@/api/query";
import { useMe } from "@/api/session";
import { Button } from "@/ds/button";
import { Dialog } from "@/ds/dialog";
import { Choices, Field, Input, Select } from "@/ds/field";
import { useErrorText } from "@/ds/layout";
import type { Words } from "@/i18n";
import { SubjectSelect } from "@/features/shared/pick";

type Kind = Schemas["DocumentView"]["kind"];
type Who = Schemas["DocumentView"]["visibility"];
type Refusal = keyof Words["library"]["file"]["code"];
const MEGABYTES = 25;
const KINDS: readonly Kind[] = ["study_guide", "exam", "exam_solution", "other"];

/** The server reads the file and may refuse it. The reason comes back as a code and is said here in plain words. */
export function Upload({ subject: start = "", onClose }: { subject?: string; onClose: () => void }) {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const { role } = useMe();
  const staff = role !== "student";
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState("");
  const [subject, setSubject] = useState(start);
  const [kind, setKind] = useState<Kind>("other");
  const [who, setWho] = useState<Who>(staff ? "everyone" : "private");
  const big = Boolean(file && file.size > MEGABYTES * 1024 * 1024);
  const send = useAction(
    (body: FormData) =>
      ok(api.POST("/api/v1/library", { body: body as unknown as Schemas["Body_uploadDocument"], bodySerializer: (form) => form as unknown as FormData })),
    { quiet: true, done: t("library.file.done"), then: onClose },
  );
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!file || big || !subject || name.trim().length < 2) return;
    const form = new FormData();
    form.set("file", file);
    form.set("title", name.trim());
    form.set("subject_id", subject);
    form.set("kind", kind);
    form.set("visibility", who);
    send.mutate(form);
  };
  const code = send.error instanceof ApiError ? send.error.field("file") : null;
  const refused = code ? t(`library.file.code.${code as Refusal}`, { defaultValue: t("library.file.code.other") }) : undefined;
  return (
    <Dialog open onClose={onClose} title={t("library.file.title")}>
      <form onSubmit={submit} className="grid gap-5 pb-2">
        <Field label={t("library.file.pick")} hint={t("library.file.pickHint", { size: MEGABYTES })} error={big ? t("library.file.tooBig") : refused}>
          <Input
            type="file" accept="application/pdf,.pdf" required className="py-2.5 file:me-4 file:rounded-xs file:border-0 file:bg-action-soft file:px-3 file:py-1.5 file:font-semibold file:text-action-ink"
            onChange={(event) => {
              const next = event.target.files?.[0] ?? null;
              setFile(next);
              send.reset();
              if (next && !name) setName(next.name.replace(/\.pdf$/i, "").slice(0, 200));
            }}
          />
        </Field>
        <Field label={t("library.file.name")}><Input required minLength={2} maxLength={200} value={name} onChange={(event) => setName(event.target.value)} /></Field>
        <div className="grid gap-5 sm:grid-cols-2">
          <SubjectSelect label={t("library.subject")} value={subject} onChange={setSubject} />
          <Field label={t("library.file.kind")}>
            <Select value={kind} onChange={(event) => setKind(event.target.value as Kind)}>{KINDS.map((item) => <option key={item} value={item}>{t(`library.kind.${item}`)}</option>)}</Select>
          </Field>
        </div>
        {staff ? (
          <Choices legend={t("library.file.who")} value={who} onChange={setWho} options={(["everyone", "staff", "private"] as const).map((item) => ({ value: item, label: t(`library.visibility.${item}`) }))} />
        ) : <p className="text-sm text-muted">{t("library.file.privateNote")}</p>}
        {send.error && !refused ? <p role="alert" className="text-sm text-bad">{errorText(send.error)}</p> : null}
        <div className="flex justify-end gap-3 border-t border-line pt-4">
          <Button onClick={onClose}>{t("common.do.cancel")}</Button>
          <Button type="submit" tone="primary" busy={send.isPending} disabled={!file || big || !subject || name.trim().length < 2}>{send.isPending ? t("library.file.busy") : t("library.file.go")}</Button>
        </div>
      </form>
    </Dialog>
  );
}
