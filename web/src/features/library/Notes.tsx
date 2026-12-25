import { useInfiniteQuery } from "@tanstack/react-query";
import { Pencil, Trash2 } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router";
import { api, ok, type Schemas } from "@/api/client";
import { notesQuery } from "@/api/queries";
import { useAction } from "@/api/query";
import { Button, Go, IconButton } from "@/ds/button";
import { Confirm, Dialog } from "@/ds/dialog";
import { Field, Textarea } from "@/ds/field";
import { Empty, ErrorState, Page, Skeleton } from "@/ds/layout";
import { NoteDialog } from "@/features/learn/question/NoteDialog";
import { SubjectSelect } from "@/features/shared/pick";
import { useFormat } from "@/i18n/format";

type Note = Schemas["NoteView"];

export function Component() {
  const { t } = useTranslation();
  const format = useFormat();
  const [params, setParams] = useSearchParams();
  const subject = params.get("subject") ?? "";
  const query = useInfiniteQuery(notesQuery(subject ? { subject_id: subject } : {}));
  const items = query.data?.pages.flatMap((page) => page.items) ?? [];
  const [editing, setEditing] = useState<string | null>(params.get("open"));
  const [removing, setRemoving] = useState<Note | null>(null);
  const [writing, setWriting] = useState(false);
  const remove = useAction((note_id: string) => ok(api.DELETE("/api/v1/notes/{note_id}", { params: { path: { note_id } } })), { done: t("common.removed"), then: () => setRemoving(null) });
  const open = items.find((item) => item.id === editing);
  return (
    <Page title={t("notes.title")} lead={t("notes.lead")} actions={<Button tone="primary" onClick={() => setWriting(true)}>{t("notes.new")}</Button>}>
      <SubjectSelect className="mb-6 max-w-72" label={t("library.subject")} all={t("notes.all")} value={subject} onChange={(id) => setParams(id ? { subject: id } : {}, { replace: true })} />
      {query.isPending ? <Skeleton className="h-80" /> : query.isError ? <ErrorState error={query.error} onRetry={() => void query.refetch()} /> : items.length ? (
        <>
          <ul className="columns-1 gap-5 md:columns-2 xl:columns-3">
            {items.map((note) => (
              <li key={note.id} className="paper mb-5 break-inside-avoid rounded-card p-5">
                <p dir="auto" className="whitespace-pre-line">{note.body}</p>
                <div className="mt-3 flex items-center justify-between gap-2 border-t border-line pt-1 text-sm text-muted">
                  <span className="flex flex-wrap gap-x-3">
                    {format.relative(note.updated_at)}
                    {note.concept_id ? <Go to={`/concepts/${note.concept_id}`} className="text-action-ink underline underline-offset-4">{t("notes.onConcept")}</Go> : null}
                    {note.document_id && note.page_number ? <Go to={`/library/${note.document_id}?page=${note.page_number}`} className="text-action-ink underline underline-offset-4">{t("notes.onPage", { page: note.page_number })}</Go> : null}
                  </span>
                  <span className="flex">
                    <IconButton icon={Pencil} label={t("notes.edit")} onClick={() => setEditing(note.id)} />
                    <IconButton icon={Trash2} label={t("common.do.remove")} onClick={() => setRemoving(note)} />
                  </span>
                </div>
              </li>
            ))}
          </ul>
          {query.hasNextPage ? <div className="mt-4 text-center"><Button busy={query.isFetchingNextPage} onClick={() => void query.fetchNextPage()}>{t("notes.more")}</Button></div> : null}
        </>
      ) : <Empty title={t("notes.empty")} body={t("notes.emptyBody")} action={<Button onClick={() => setWriting(true)}>{t("notes.new")}</Button>} />}
      <NoteDialog open={writing} onClose={() => setWriting(false)} title={t("notes.new")} about={subject ? { subject_id: subject } : {}} />
      {open ? <Edit key={open.id} note={open} onClose={() => setEditing(null)} /> : null}
      <Confirm open={Boolean(removing)} danger onClose={() => setRemoving(null)} title={t("notes.removeTitle")} body={t("notes.removeBody")} action={t("common.do.remove")} busy={remove.isPending} onConfirm={() => removing && remove.mutate(removing.id)} />
    </Page>
  );
}

function Edit({ note, onClose }: { note: Note; onClose: () => void }) {
  const { t } = useTranslation();
  const [body, setBody] = useState(note.body);
  const save = useAction((text: string) => ok(api.PATCH("/api/v1/notes/{note_id}", { params: { path: { note_id: note.id } }, body: { body: text } })), { done: t("common.saved"), then: onClose });
  return (
    <Dialog
      open onClose={onClose} title={t("notes.edit")}
      footer={<><Button onClick={onClose}>{t("common.do.cancel")}</Button><Button tone="primary" busy={save.isPending} disabled={!body.trim()} onClick={() => save.mutate(body.trim())}>{t("common.do.save")}</Button></>}
    >
      <Field label={t("session.noteBody")}><Textarea autoFocus rows={8} maxLength={8000} value={body} onChange={(event) => setBody(event.target.value)} /></Field>
    </Dialog>
  );
}
