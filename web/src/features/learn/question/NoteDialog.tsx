import { useState } from "react";
import { useTranslation } from "react-i18next";
import { api, ok, type Schemas } from "@/api/client";
import { useAction } from "@/api/query";
import { Button } from "@/ds/button";
import { Dialog } from "@/ds/dialog";
import { Field, Textarea } from "@/ds/field";

/** A private note, tied to whatever the learner was looking at. */
export function NoteDialog({ open, onClose, title, about }: {
  open: boolean; onClose: () => void; title: string; about: Omit<Schemas["NoteCreate"], "body">;
}) {
  const { t } = useTranslation();
  const [body, setBody] = useState("");
  const save = useAction((text: string) => ok(api.POST("/api/v1/notes", { body: { ...about, body: text } })), {
    done: t("session.noteSaved"),
    then: () => {
      setBody("");
      onClose();
    },
  });
  return (
    <Dialog
      open={open} onClose={onClose} title={title}
      footer={
        <>
          <Button onClick={onClose}>{t("common.do.cancel")}</Button>
          <Button tone="primary" busy={save.isPending} disabled={!body.trim()} onClick={() => save.mutate(body.trim())}>{t("common.do.save")}</Button>
        </>
      }
    >
      <Field label={t("session.noteBody")}><Textarea autoFocus rows={6} maxLength={8000} value={body} onChange={(event) => setBody(event.target.value)} /></Field>
    </Dialog>
  );
}
