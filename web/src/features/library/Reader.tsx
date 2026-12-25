import { useQuery } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, Download, Highlighter, Lock, NotebookPen, Pencil, Trash2, X } from "lucide-react";
import { lazy, Suspense, useRef, useState, type KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useParams, useSearchParams } from "react-router";
import { api, ApiError, ok, type Schemas } from "@/api/client";
import { documentQuery, libraryQuery } from "@/api/queries";
import { queries, useAction } from "@/api/query";
import { useMe } from "@/api/session";
import { Button, ButtonLink, buttonClass, Go, IconButton } from "@/ds/button";
import { cx } from "@/ds/cx";
import { Confirm, Dialog } from "@/ds/dialog";
import { Choices, Field, Input, Select } from "@/ds/field";
import { Chip, DemoTag, Empty, ErrorState, Loaded, Page, Skeleton } from "@/ds/layout";
import { Mixed } from "@/ds/mixed";
import { Tabs } from "@/ds/tabs";
import { NoteDialog } from "@/features/learn/question/NoteDialog";
import { useFormat } from "@/i18n/format";
import { paragraphs, parts, selected, toChars } from "./marks";

const PdfPage = lazy(() => import("./PdfPage"));

type Doc = Schemas["DocumentDetail"];
type Tone = Schemas["HighlightView"]["tone"];
const TONES: readonly Tone[] = ["key", "definition", "question"];
const PAINT: Record<Tone, string> = { key: "mark-key", definition: "mark-definition", question: "mark-question" };

export function Component() {
  const { t } = useTranslation();
  const { documentId = "" } = useParams();
  const query = useQuery(documentQuery(documentId));
  if (!query.data) return <Page title={t("library.title")} hideTitle><Loaded query={query} skeleton={<Skeleton className="h-[34rem]" />}>{() => null}</Loaded></Page>;
  return <Reader key={documentId} doc={query.data} />;
}

function Reader({ doc }: { doc: Doc }) {
  const { t } = useTranslation();
  const format = useFormat();
  const { role } = useMe();
  const student = role === "student";
  const [params, setParams] = useSearchParams();
  const last = Math.max(1, doc.page_count);
  const page = Math.min(last, Math.max(1, Number(params.get("page")) || 1));
  const view = params.get("view") === "original" || !doc.has_text ? "original" : "text";
  const [writing, setWriting] = useState(false);
  const [editing, setEditing] = useState(false);
  const go = (to: number) => {
    setParams({ ...Object.fromEntries(params), page: String(Math.min(last, Math.max(1, to))) }, { replace: true });
    scrollTo({ top: 0 });
  };
  const keys = (event: KeyboardEvent) => {
    if ((event.target as HTMLElement).closest("input, textarea, select, [role=tablist], dialog")) return;
    if (event.key === "PageDown" && event.altKey) go(page + 1);
    if (event.key === "PageUp" && event.altKey) go(page - 1);
  };
  const outline = doc.outline.filter((item) => item.section);
  const label = t("reader.page", { page: format.number(page) });
  return (
    <Page
      title={doc.title}
      eyebrow={<Go to={`/library?subject=${doc.subject_id}`} className="tap inline-flex items-center text-action-ink">{t("reader.back")}</Go>}
      lead={
        <span className="flex flex-wrap items-center gap-2 pt-1">
          <Chip>{t(`library.kind.${doc.kind}`)}</Chip>
          {doc.year ? <Chip>{t("library.year", { year: doc.year })}</Chip> : null}
          {doc.visibility !== "everyone" ? <Chip>{t(`library.visibility.${doc.visibility}`)}</Chip> : null}
          <DemoTag show={doc.origin === "synthetic"} />
        </span>
      }
      actions={
        <>
          {student && !doc.locked ? <Button icon={NotebookPen} onClick={() => setWriting(true)}>{t("reader.note")}</Button> : null}
          {doc.has_file && !doc.locked ? <a href={`/api/v1/library/${doc.id}/file`} download={`${doc.title}.pdf`} className={buttonClass({})}><Download aria-hidden className="size-4.5" strokeWidth={1.75} />{t("reader.download")}</a> : null}
          {doc.editable ? <Button icon={Pencil} onClick={() => setEditing(true)}>{t("reader.edit")}</Button> : null}
        </>
      }
    >
      {doc.locked ? (
        <div className="grid justify-items-center gap-3 py-14 text-center">
          <Lock aria-hidden className="size-10 text-accent-ink" strokeWidth={1.4} />
          <h2 className="text-2xl">{t("library.lockedTitle")}</h2>
          <p className="max-w-md text-muted">{t("library.lockedBody")}</p>
          <ButtonLink tone="primary" className="mt-3" to={`/exams?subject=${doc.subject_id}`}>{t("library.goExam")}</ButtonLink>
        </div>
      ) : (
        <div onKeyDown={keys} className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_17rem]">
          <div className="order-2 min-w-0 lg:order-1">
            <PageTurner page={page} last={last} onGo={go} />
            <div className="mt-4">
              {doc.has_text && doc.has_file ? (
                <Tabs
                  label={doc.title} value={view} onChange={(key) => setParams({ page: String(page), ...(key === "original" && { view: key }) }, { replace: true })}
                  tabs={[{ key: "text", label: t("reader.text") }, { key: "original", label: t("reader.original") }]}
                >
                  {view === "text" ? <TextPage doc={doc} page={page} student={student} /> : <Original doc={doc} page={page} label={label} />}
                </Tabs>
              ) : doc.has_text ? <TextPage doc={doc} page={page} student={student} /> : <Original doc={doc} page={page} label={label} />}
            </div>
            <div className="mt-6 flex justify-between gap-3">
              <Button icon={ChevronRight} className="ltr:[&>svg]:-scale-x-100" disabled={page <= 1} onClick={() => go(page - 1)}>{t("reader.previous")}</Button>
              <Button after={ChevronLeft} className="ltr:[&>svg]:-scale-x-100" disabled={page >= last} onClick={() => go(page + 1)}>{t("reader.next")}</Button>
            </div>
          </div>
          {outline.length > 1 ? (
            <nav aria-label={t("reader.outline")} className="order-1 lg:order-2">
              <details open className="lg:sticky lg:top-24">
                <summary className="tap flex cursor-pointer items-center font-semibold">{t("reader.outline")}</summary>
                <ol className="max-h-56 overflow-y-auto border-s border-line lg:max-h-[70dvh]">
                  {outline.map((item) => (
                    <li key={item.page_number}>
                      <button
                        type="button" aria-current={item.page_number === page ? "page" : undefined} onClick={() => go(item.page_number)}
                        className={cx("flex min-h-11 w-full items-center justify-between gap-3 border-s-2 py-1.5 ps-4 text-start text-sm", item.page_number === page ? "-ms-px border-accent font-semibold" : "-ms-px border-transparent text-muted hover:text-text")}
                      >
                        <span dir="auto"><Mixed>{item.section ?? ""}</Mixed></span><span className="num">{format.number(item.page_number)}</span>
                      </button>
                    </li>
                  ))}
                </ol>
              </details>
            </nav>
          ) : null}
        </div>
      )}
      {student ? <NoteDialog open={writing} onClose={() => setWriting(false)} title={`${t("reader.note")} ${format.number(page)}`} about={{ document_id: doc.id, page_number: page, subject_id: doc.subject_id }} /> : null}
      {editing ? <Edit doc={doc} onClose={() => setEditing(false)} /> : null}
    </Page>
  );
}

function PageTurner({ page, last, onGo }: { page: number; last: number; onGo: (page: number) => void }) {
  const { t } = useTranslation();
  const [draft, setDraft] = useState<string | null>(null);
  const leave = () => {
    if (draft) onGo(Number(draft) || page);
    setDraft(null);
  };
  return (
    <div className="flex items-center gap-1">
      <IconButton icon={ChevronRight} flip={false} className="ltr:-scale-x-100" label={t("reader.previous")} disabled={page <= 1} onClick={() => onGo(page - 1)} />
      <label className="flex items-center gap-2 text-sm">
        <span className="sr-only">{t("reader.goTo")}</span>
        <input
          inputMode="numeric" value={draft ?? String(page)} onChange={(event) => setDraft(event.target.value.replace(/\D/g, ""))} onBlur={leave}
          onKeyDown={(event) => event.key === "Enter" && leave()} className="num h-11 w-14 rounded-control border border-edge/55 bg-raised text-center font-semibold"
        />
        <span className="num text-muted">{t("common.of", { done: "", total: last }).trim()}</span>
      </label>
      <IconButton icon={ChevronLeft} className="ltr:-scale-x-100" label={t("reader.next")} disabled={page >= last} onClick={() => onGo(page + 1)} />
    </div>
  );
}

function Original({ doc, page, label }: { doc: Doc; page: number; label: string }) {
  return <Suspense fallback={<Skeleton className="h-[70dvh]" />}><PdfPage id={doc.id} page={page} label={label} /></Suspense>;
}

function TextPage({ doc, page, student }: { doc: Doc; page: number; student: boolean }) {
  const { t } = useTranslation();
  const key = ["library", doc.id, "page", page];
  const query = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => ok(api.GET("/api/v1/library/{document_id}/pages/{page_number}", { signal, params: { path: { document_id: doc.id, page_number: page } } })),
  });
  if (query.error instanceof ApiError && query.error.status === 404) return <Empty title={t("reader.noText")} body={doc.has_file ? t("reader.noTextBody") : undefined} />;
  if (query.error) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  if (!query.data) return <Skeleton className="h-[30rem]" />;
  return <Text key={page} doc={doc} view={query.data} student={student} />;
}

function Text({ doc, view, student }: { doc: Doc; view: Schemas["PageView"]; student: boolean }) {
  const { t } = useTranslation();
  const format = useFormat();
  const root = useRef<HTMLDivElement>(null);
  const [range, setRange] = useState<{ start: number; end: number } | null>(null);
  const refresh = () => void queries.invalidateQueries({ queryKey: ["library", doc.id, "page", view.page_number] });
  const add = useAction(
    (body: Schemas["HighlightCreate"]) => ok(api.POST("/api/v1/library/{document_id}/highlights", { params: { path: { document_id: doc.id } }, body })),
    { done: t("reader.marked"), keep: true, then: () => { setRange(null); getSelection()?.removeAllRanges(); refresh(); } },
  );
  const drop = useAction((highlight_id: string) => ok(api.DELETE("/api/v1/highlights/{highlight_id}", { params: { path: { highlight_id } } })), { keep: true, then: refresh });
  const read = () => {
    if (!student || !root.current) return;
    const next = selected(root.current, getSelection());
    if (next) setRange(next);
  };
  return (
    <div className="paper rounded-card px-5 py-7 sm:px-10 sm:py-10">
      {view.section ? <h2 dir="auto" className="mb-4 text-2xl font-light"><Mixed>{view.section}</Mixed></h2> : null}
      <div ref={root} onPointerUp={() => setTimeout(read)} onKeyUp={read} className="max-w-[70ch] text-lg leading-[2]">
        {paragraphs(view.body).map(({ text, at, place }) => {
          if (!place) return null;
          return (
            <div key={at} className="group relative">
              <p dir="auto" className="mb-3">
                {parts(text, at, view.highlights).map((part) => (
                  <span key={part.at} data-at={part.at} className={part.mark ? PAINT[part.mark.tone] : undefined}>{part.text}</span>
                ))}
              </p>
              {student ? (
                <IconButton
                  icon={Highlighter} label={t("reader.markParagraph", { number: format.number(place) })} onClick={() => setRange({ start: at, end: at + toChars(text, text.length) })}
                  className="absolute -end-11 top-0 hidden opacity-0 group-focus-within:opacity-100 group-hover:opacity-100 xl:inline-grid"
                />
              ) : null}
            </div>
          );
        })}
      </div>
      {student ? (
        <section className="mt-6 border-t border-line pt-4">
          <h3 className="font-semibold">{t("reader.marks")}</h3>
          {view.highlights.length ? (
            <ul className="mt-2 grid gap-2">
              {view.highlights.map((mark) => (
                <li key={mark.id} className="flex items-start justify-between gap-3">
                  <p dir="auto" className="min-w-0"><span className="me-2 text-sm text-muted">{t(`reader.tone.${mark.tone}`)}:</span><span className={cx("line-clamp-2", PAINT[mark.tone])}>{mark.quote}</span></p>
                  <IconButton icon={X} label={t("reader.unmark")} disabled={drop.isPending} onClick={() => drop.mutate(mark.id)} />
                </li>
              ))}
            </ul>
          ) : <p className="text-sm text-muted">{t("reader.noMarks")} {t("reader.markHelp")}</p>}
        </section>
      ) : null}
      {range ? (
        <div role="toolbar" aria-label={t("reader.mark")} className="glass fixed inset-x-3 bottom-[calc(5rem+env(safe-area-inset-bottom))] z-40 mx-auto flex w-fit max-w-[calc(100vw-1.5rem)] flex-wrap items-center gap-1 rounded-card p-2 lg:bottom-6">
          {TONES.map((tone) => (
            <Button key={tone} tone="plain" size="sm" disabled={add.isPending} onClick={() => add.mutate({ page_number: view.page_number, start_offset: range.start, end_offset: range.end, tone })}>
              <span aria-hidden className={cx("size-4 rounded-xs", PAINT[tone])} />{t(`reader.tone.${tone}`)}
            </Button>
          ))}
          <IconButton icon={X} label={t("common.do.cancel")} onClick={() => setRange(null)} />
        </div>
      ) : null}
    </div>
  );
}

function Edit({ doc, onClose }: { doc: Doc; onClose: () => void }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { role } = useMe();
  const staff = role !== "student";
  const path = { params: { path: { document_id: doc.id } } };
  const [form, setForm] = useState({ title: doc.title, kind: doc.kind, visibility: doc.visibility, year: doc.year ? String(doc.year) : "", pair: doc.paired_document_id ?? "" });
  const [removing, setRemoving] = useState(false);
  const exams = useQuery({ ...libraryQuery({ subject_id: doc.subject_id, kind: "exam" }), enabled: form.kind === "exam_solution" });
  const save = useAction((body: Schemas["DocumentUpdate"]) => ok(api.PATCH("/api/v1/library/{document_id}", { ...path, body })), { done: t("common.saved"), then: onClose });
  const remove = useAction(() => ok(api.DELETE("/api/v1/library/{document_id}", path)), { done: t("common.removed"), then: () => void navigate("/library", { replace: true }) });
  if (removing)
    return <Confirm open danger onClose={() => setRemoving(false)} title={t("reader.removeTitle", { title: doc.title })} body={t("reader.removeBody")} action={t("reader.remove")} busy={remove.isPending} onConfirm={() => remove.mutate()} />;
  return (
    <Dialog
      open onClose={onClose} title={t("reader.edit")}
      footer={
        <>
          <Button tone="danger" icon={Trash2} className="me-auto" onClick={() => setRemoving(true)}>{t("reader.remove")}</Button>
          <Button onClick={onClose}>{t("common.do.cancel")}</Button>
          <Button
            tone="primary" busy={save.isPending} disabled={form.title.trim().length < 2}
            onClick={() => save.mutate({ title: form.title.trim(), kind: form.kind, visibility: form.visibility, year: form.year ? Number(form.year) : null, ...(form.kind === "exam_solution" && { paired_document_id: form.pair || null }) })}
          >
            {t("common.do.save")}
          </Button>
        </>
      }
    >
      <div className="grid gap-5">
        <Field label={t("library.file.name")}><Input maxLength={200} value={form.title} onChange={(event) => setForm({ ...form, title: event.target.value })} /></Field>
        <div className="grid gap-5 sm:grid-cols-2">
          <Field label={t("library.file.kind")}>
            <Select value={form.kind} onChange={(event) => setForm({ ...form, kind: event.target.value as Doc["kind"] })}>
              {(["study_guide", "exam", "exam_solution", "other"] as const).map((item) => <option key={item} value={item}>{t(`library.kind.${item}`)}</option>)}
            </Select>
          </Field>
          <Field label={t("library.year", { year: "" }).trim()} optional><Input inputMode="numeric" maxLength={4} value={form.year} onChange={(event) => setForm({ ...form, year: event.target.value.replace(/\D/g, "") })} /></Field>
        </div>
        {form.kind === "exam_solution" ? (
          <Field label={t("reader.pair")}>
            <Select value={form.pair} onChange={(event) => setForm({ ...form, pair: event.target.value })}>
              <option value="">{t("reader.noPair")}</option>
              {exams.data?.items.map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}
            </Select>
          </Field>
        ) : null}
        {staff ? (
          <Choices legend={t("library.file.who")} value={form.visibility} onChange={(visibility) => setForm({ ...form, visibility })} options={(["everyone", "staff", "private"] as const).map((item) => ({ value: item, label: t(`library.visibility.${item}`) }))} />
        ) : null}
      </div>
    </Dialog>
  );
}
