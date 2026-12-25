import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { BookOpenText, FlaskConical, NotebookPen, Shuffle } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams, useSearchParams } from "react-router";
import type { Schemas } from "@/api/client";
import { conceptQuery, notesQuery, universeQuery } from "@/api/queries";
import { useMe } from "@/api/session";
import { labPath, studyPath } from "@/app/paths";
import { Button, ButtonLink, Go } from "@/ds/button";
import { Choices } from "@/ds/field";
import { Chip, DemoTag, Empty, Loaded, Page, Panel, Skeleton } from "@/ds/layout";
import { Lamp } from "@/ds/mastery";
import { Mixed, Prose } from "@/ds/mixed";
import { scheduleQuery } from "@/features/memory/data";
import { useFormat, useTitle } from "@/i18n/format";
import { Figure } from "./figure/Figure";
import { SourceLink } from "./question/Feedback";
import { NoteDialog } from "./question/NoteDialog";

type Detail = Schemas["ConceptDetail"];
type Variant = Schemas["ExplanationView"]["variant"];
const VARIANTS: readonly Variant[] = ["primary", "alternate", "analogy", "mnemonic"];

export function Component() {
  const { conceptId = "" } = useParams();
  const query = useQuery(conceptQuery(conceptId));
  const { t } = useTranslation();
  if (!query.data) return <Page title={t("concept.explain")} hideTitle><Loaded query={query} skeleton={<Skeleton className="h-[32rem]" />}>{() => null}</Loaded></Page>;
  return <Concept key={conceptId} concept={query.data} />;
}

function Concept({ concept }: { concept: Detail }) {
  const { t } = useTranslation();
  const title = useTitle();
  const format = useFormat();
  const { role } = useMe();
  const student = role === "student";
  const [params] = useSearchParams();
  const [writing, setWriting] = useState(params.get("note") === "1");
  const figure = useRef<HTMLDivElement>(null);
  const links = useRef<HTMLDivElement>(null);
  const view = params.get("view");
  useEffect(() => {
    const at = { figure, links }[view as "figure"];
    at?.current?.scrollIntoView({ block: "start" });
  }, [view]);
  const lab = concept.lab_id ? labPath(concept.lab_id, concept.lab_scenario, concept.id) : null;
  return (
    <Page
      title={title(concept.title)} lead={<span dir="auto"><Mixed>{concept.summary}</Mixed></span>}
      eyebrow={<Go to={student ? `/universe/${concept.subject_id}` : `/studio/content/${concept.subject_id}`} className="tap inline-flex items-center text-action-ink">{title(concept.chapter_title)}</Go>}
      actions={student ? (
        <>
          <ButtonLink tone="primary" icon={BookOpenText} to={studyPath(concept.id)}>{t("concept.start")}</ButtonLink>
          <ButtonLink icon={Shuffle} to={`/practice?concept=${concept.id}`}>{t("concept.practice")}</ButtonLink>
        </>
      ) : undefined}
    >
      <div className="mb-6 flex flex-wrap items-center gap-2">
        <Chip>{t("question.difficulty", { level: t(`common.difficulty.${String(concept.difficulty) as "1"}`) })}</Chip>
        <Chip>{t("concept.minutes", { duration: format.duration(concept.minutes) })}</Chip>
        <DemoTag show={concept.synthetic} />
      </div>
      <div className="grid gap-7 xl:grid-cols-[minmax(0,1fr)_21rem]">
        <div className="grid min-w-0 content-start gap-7">
          <Explanations items={concept.explanations.filter((item) => item.published)} wanted={params.get("variant")} />
          {concept.visual ? (
            <section ref={figure} className="scroll-mt-24">
              <h2 className="mb-3 text-xl">{t("concept.figure")}</h2>
              <Figure figure={concept.visual} />
            </section>
          ) : null}
          {lab ? (
            <Go to={lab} className="on-chrome group relative flex items-center gap-5 overflow-hidden rounded-card bg-chrome p-6 text-chrome-ink no-underline shadow-lift">
              <span aria-hidden className="tiled absolute inset-0 opacity-[0.05]" />
              <FlaskConical aria-hidden className="relative size-9 text-accent" strokeWidth={1.4} />
              <span className="relative">
                <span className="block text-lg font-semibold">{t("concept.lab")}</span>
                <span className="block text-chrome-muted">{t(`common.lab.${concept.lab_id as "network"}`)}</span>
              </span>
            </Go>
          ) : null}
          <section ref={links} className="scroll-mt-24">
            <h2 className="mb-3 text-xl">{t("concept.links")}</h2>
            <Links concept={concept} />
          </section>
        </div>
        <aside className="grid content-start gap-5">
          {student ? <><Standing concept={concept} /><Notes concept={concept} onAdd={() => setWriting(true)} /></> : null}
        </aside>
      </div>
      <NoteDialog open={student && writing} onClose={() => setWriting(false)} title={t("session.noteTitle", { title: title(concept.title) })} about={{ concept_id: concept.id, subject_id: concept.subject_id }} />
    </Page>
  );
}

function Explanations({ items, wanted }: { items: Schemas["ExplanationView"][]; wanted: string | null }) {
  const { t } = useTranslation();
  const ordered = VARIANTS.flatMap((variant) => items.filter((item) => item.variant === variant));
  const [at, setAt] = useState(() => (ordered.find((item) => item.variant === wanted) ?? ordered[0])?.id ?? "");
  const shown = ordered.find((item) => item.id === at) ?? ordered[0];
  if (!shown) return <Empty compact title={t("concept.noExplain")} />;
  return (
    <section>
      {ordered.length > 1 ? (
        <div className="mb-5">
          <Choices silent legend={t("concept.explain")} value={shown.id} onChange={setAt} options={ordered.map((item) => ({ value: item.id, label: t(`concept.variant.${item.variant}`) }))} />
        </div>
      ) : null}
      <article key={shown.id} className="stage grid gap-5">
        <Prose text={shown.body} className="text-lg" />
        <div className="flex flex-wrap items-center gap-x-5 gap-y-1 text-sm text-muted">
          <SourceLink source={shown.source} />
          {shown.author_name ? <span>{t("concept.written", { name: shown.author_name })}</span> : null}
          {shown.source ? null : <DemoTag show={shown.synthetic} />}
        </div>
      </article>
    </section>
  );
}

function Links({ concept }: { concept: Detail }) {
  const { t } = useTranslation();
  const title = useTitle();
  const groups = [["before", concept.prerequisites], ["after", concept.unlocks], ["related", concept.related]] as const;
  if (!groups.some(([, items]) => items.length)) return <p className="text-muted">{t("concept.noLinks")}</p>;
  return (
    <div className="grid gap-6 md:grid-cols-3">
      {groups.map(([kind, items]) =>
        items.length ? (
          <div key={kind}>
            <h3 className="mb-2 text-sm text-muted">{t(`concept.${kind}`)}</h3>
            <ul className="grid gap-3.5">
              {items.map((item) => (
                <li key={item.id} className="border-s-2 border-accent ps-3.5">
                  <Go to={`/concepts/${item.id}`} className="font-semibold text-action-ink underline-offset-4 hover:underline">{title(item.title)}</Go>
                  <p dir="auto" className="text-sm text-muted"><Mixed>{item.reason}</Mixed></p>
                </li>
              ))}
            </ul>
          </div>
        ) : null,
      )}
    </div>
  );
}

function Standing({ concept }: { concept: Detail }) {
  const { t } = useTranslation();
  const format = useFormat();
  const universe = useQuery(universeQuery);
  const schedule = useQuery(scheduleQuery(concept.id));
  const mastery = universe.data?.nodes.find((node) => node.id === concept.id)?.mastery;
  if (!mastery) return <Skeleton className="h-44" />;
  const missing = mastery.missing as Record<string, number>;
  const parts = [
    missing.correct ? t("session.done.missingCorrect", { count: missing.correct }) : "",
    missing.days ? t("session.done.missingDays", { count: missing.days }) : "",
  ].filter(Boolean);
  const item = schedule.data?.item;
  return (
    <Panel title={t("concept.state")}>
      <div className="flex items-center gap-3.5">
        <Lamp state={mastery.state} className="size-11" label={false} />
        <div>
          <p className="text-lg font-semibold">{t(`common.state.${mastery.state}`)}</p>
          <p className="text-sm text-muted">{t(`common.stateHelp.${mastery.state}`)}</p>
        </div>
      </div>
      {mastery.attempts ? (
        <p className="num mt-4 text-sm">{t("concept.evidence", { correct: mastery.correct, attempts: t("common.unit.attempts", { count: mastery.attempts }), days: t("concept.distinctDays", { count: mastery.distinct_days }) })}</p>
      ) : null}
      {mastery.state !== "mastered" && parts.length ? <p className="mt-2 text-sm text-muted">{t("session.done.missing", { parts: parts.join("، ") })}</p> : null}
      {item ? <p className="mt-2 text-sm">{t(item.days_overdue ? "session.schedule.late" : "session.schedule.next", { when: format.relative(item.due_on) })}</p> : null}
      {mastery.attempts ? <ButtonLink tone="plain" size="sm" className="-ms-3 mt-2" to={`/memory/history/${concept.id}`}>{t("concept.history")}</ButtonLink> : null}
    </Panel>
  );
}

function Notes({ concept, onAdd }: { concept: Detail; onAdd: () => void }) {
  const { t } = useTranslation();
  const format = useFormat();
  const query = useInfiniteQuery(notesQuery({ concept_id: concept.id }));
  const notes = query.data?.pages.flatMap((page) => page.items) ?? [];
  return (
    <Panel title={t("concept.notes")} action={<Button size="sm" tone="plain" icon={NotebookPen} onClick={onAdd}>{t("concept.addNote")}</Button>}>
      {notes.length ? (
        <ul className="grid gap-4">
          {notes.slice(0, 4).map((note) => (
            <li key={note.id}>
              <p dir="auto" className="line-clamp-4 whitespace-pre-line">{note.body}</p>
              <p className="mt-0.5 text-xs text-muted">{format.relative(note.updated_at)}</p>
            </li>
          ))}
        </ul>
      ) : <p className="text-sm text-muted">{t("concept.noNotes")}</p>}
    </Panel>
  );
}
