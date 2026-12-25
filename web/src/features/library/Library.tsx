import { useQuery } from "@tanstack/react-query";
import { FileUp, Lock, Search } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useSearchParams } from "react-router";
import type { Schemas } from "@/api/client";
import { libraryQuery, subjectsQuery } from "@/api/queries";
import { useMe } from "@/api/session";
import { Button, ButtonLink, Go } from "@/ds/button";
import { cx } from "@/ds/cx";
import { Choices, Field, Input } from "@/ds/field";
import { DemoTag, Empty, Loaded, Page, Skeleton } from "@/ds/layout";
import { SubjectSelect } from "@/features/shared/pick";
import { Niche } from "@/features/home/Arcade";
import { useFormat, useTitle } from "@/i18n/format";
import { onShelf } from "./shelf";
import { Upload } from "./Upload";

type Doc = Schemas["DocumentView"];
type Kind = Doc["kind"];
const KINDS = ["study_guide", "exam", "exam_solution", "other"] as const satisfies readonly Kind[];

export function Component() {
  const { t } = useTranslation();
  const title = useTitle();
  const { role } = useMe();
  const [params, setParams] = useSearchParams();
  const subject = params.get("subject") ?? "";
  const kind = KINDS.find((item) => item === params.get("kind"));
  const [adding, setAdding] = useState(false);
  const subjects = useQuery(subjectsQuery);
  const query = useQuery(libraryQuery({ ...(subject && { subject_id: subject }), ...(kind && { kind }) }));
  const set = (patch: Record<string, string>) =>
    setParams(Object.fromEntries(Object.entries({ subject, kind: kind ?? "", ...patch }).filter(([, value]) => value)), { replace: true });
  return (
    <Page
      title={t("library.title")} lead={t("library.lead")}
      actions={
        <>
          {role === "student" ? <ButtonLink to="/notes">{t("library.notes")}</ButtonLink> : null}
          <Button tone="primary" icon={FileUp} onClick={() => setAdding(true)}>{t("library.upload")}</Button>
        </>
      }
    >
      <SearchBar subject={subject} />
      <div className="mt-6 mb-8 flex flex-wrap items-end gap-x-8 gap-y-4">
        <SubjectSelect className="w-full sm:w-72" label={t("library.subject")} all={t("library.all")} value={subject} onChange={(id) => set({ subject: id })} />
        <Choices
          silent legend={t("library.show")} value={kind ?? "all"} onChange={(value) => set({ kind: value === "all" ? "" : value })}
          options={(["all", ...KINDS] as const).map((item) => ({ value: item, label: t(`library.kinds.${item}`) }))}
        />
      </div>
      <Loaded query={query} skeleton={<Skeleton className="h-96" />}>
        {({ items }) => {
          const shelves = (subjects.data?.items ?? []).flatMap((shelf) => {
            const docs = items.filter((item) => item.subject_id === shelf.id);
            return docs.length ? [{ shelf, docs }] : [];
          });
          return shelves.length ? (
            <div className="grid gap-10">
              {shelves.map(({ shelf, docs }) => {
                const demo = docs.every((doc) => doc.origin === "synthetic");
                return (
                  <section key={shelf.id} aria-label={title(shelf.title)}>
                    <div className="mb-2 flex flex-wrap items-center gap-3">
                      {subject ? null : <h2 className="text-xl"><Go to={`/library?subject=${shelf.id}`} className="text-text no-underline hover:text-action-ink">{title(shelf.title)}</Go></h2>}
                      <DemoTag show={demo} />
                    </div>
                    <ul className={subject ? "shelf" : "shelf-row"} tabIndex={subject ? undefined : 0}>
                      {onShelf(docs).map((doc) => <li key={doc.id}><Volume doc={doc} code={shelf.code} tag={!demo} /></li>)}
                    </ul>
                  </section>
                );
              })}
            </div>
          ) : <Empty title={t("library.empty")} body={t("library.emptyBody")} action={<Button icon={FileUp} onClick={() => setAdding(true)}>{t("library.upload")}</Button>} />;
        }}
      </Loaded>
      {adding ? <Upload subject={subject} onClose={() => setAdding(false)} /> : null}
    </Page>
  );
}

export function SearchBar({ subject = "", start = "" }: { subject?: string; start?: string }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [text, setText] = useState(start);
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (text.trim().length >= 2) void navigate(`/library/search?${new URLSearchParams({ q: text.trim(), ...(subject && { subject }) })}`);
  };
  return (
    <form role="search" onSubmit={submit} className="paper flex max-w-3xl items-end gap-3 rounded-card p-4">
      <Field label={t("library.search")} className="min-w-0 flex-1"><Input type="search" maxLength={120} placeholder={t("library.searchHint")} value={text} onChange={(event) => setText(event.target.value)} /></Field>
      <Button type="submit" size="md" icon={Search} className="min-h-12">{t("library.searchGo")}</Button>
    </form>
  );
}

/** A book by its cover: guides show the subject's niche, papers their year, and locked solutions stay behind the lattice. */
function Volume({ doc, code, tag }: { doc: Doc; code: string; tag: boolean }) {
  const { t } = useTranslation();
  const format = useFormat();
  const picture = doc.kind === "study_guide" ? 4 : doc.locked ? 0 : null;
  const answers = doc.kind === "exam_solution";
  return (
    <Go to={`/library/${doc.id}`} className="group block rounded-control text-text no-underline">
      <span
        aria-hidden
        className={cx(
          "relative block aspect-[3/4] overflow-hidden rounded-s-xs rounded-e-control border border-line shadow-lift transition-transform duration-(--normal) group-hover:-translate-y-1.5",
          answers ? "bg-accent-soft" : "bg-raised",
        )}
      >
        {picture === null ? (
          <>
            <span className="tiled absolute inset-0 opacity-[0.07]" />
            <svg viewBox="0 0 90 120" className="absolute inset-0 size-full" fill="none">
              <path d="M18 120V62c0-20 12-32 27-38 15 6 27 18 27 38v58" fill="color-mix(in srgb, var(--accent) 12%, transparent)" stroke="var(--accent)" strokeWidth="1.200" />
              <path d="M45 9l1.700 3.300 3.500-1.200-1.200 3.500L52.300 16.300 49 18l1.200 3.500-3.500-1.200L45 23.600l-1.700-3.300-3.500 1.200L41 18l-3.300-1.700 3.300-1.700-1.200-3.500 3.500 1.200z" fill="var(--accent)" />
              {answers ? <path d="M34 92l7 7 15-16" stroke="var(--accent-ink)" strokeWidth="2.400" strokeLinecap="round" strokeLinejoin="round" /> : null}
            </svg>
            <span className="num absolute inset-x-0 top-[48%] text-center text-3xl font-light">{doc.year ? format.text(String(doc.year)) : ""}</span>
          </>
        ) : <Niche code={code} stage={picture} className="absolute inset-0 size-full object-cover object-[50%_42%]" />}
        <span className="absolute inset-y-0 start-0 w-3.5 bg-linear-to-l from-transparent to-black/25 ltr:bg-linear-to-r ltr:from-black/25 ltr:to-transparent" />
        {doc.locked ? (
          <span className="absolute inset-x-0 bottom-0 grid place-items-center bg-linear-to-t from-black/80 to-transparent pt-12 pb-3 text-white"><Lock className="size-6" strokeWidth={1.75} /></span>
        ) : null}
      </span>
      <span className="mt-3 block text-sm leading-snug font-semibold"><bdi>{doc.title}</bdi></span>
      <span className="mt-0.5 block text-xs text-muted">{t(`library.kind.${doc.kind}`)}{doc.page_count ? `، ${t("common.unit.pages", { count: doc.page_count })}` : ""}</span>
      {doc.locked ? <span className="block text-xs text-accent-ink">{t("library.locked")}</span> : null}
      {doc.visibility !== "everyone" ? <span className="block text-xs text-muted">{t(`library.visibility.${doc.visibility}`)}</span> : null}
      {tag && doc.origin === "synthetic" ? <span className="mt-1.5 block"><DemoTag /></span> : null}
    </Go>
  );
}
