import { useQuery } from "@tanstack/react-query";
import { ArrowRight, BookOpenText, FilePenLine, FlaskConical, LibraryBig, ListTree } from "lucide-react";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams, useSearchParams } from "react-router";
import { ApiError, type Schemas } from "@/api/client";
import { universeQuery } from "@/api/queries";
import { labPath, studyPath } from "@/app/paths";
import { Button, ButtonLink, Go } from "@/ds/button";
import { cx } from "@/ds/cx";
import { Dialog } from "@/ds/dialog";
import { DemoTag, Empty, ErrorState, Loaded, Page, Skeleton } from "@/ds/layout";
import { Lamp, Spread, type MasteryState } from "@/ds/mastery";
import { Mixed } from "@/ds/mixed";
import { Tabs } from "@/ds/tabs";
import { Niche } from "@/features/home/Arcade";
import { useFormat, useTitle } from "@/i18n/format";
import { Wired } from "./figure/links";
import { constellation, wobble } from "./sky/layout";
import { Star, StarDefs } from "./sky/Star";

type Data = Schemas["Universe"];
type Node = Schemas["UniverseNode"];
type Subject = Schemas["SubjectProgress"];
const STATES: readonly MasteryState[] = ["mastered", "review", "learning", "weak", "unseen"];

export function Component() {
  const { t } = useTranslation();
  const { subjectId } = useParams();
  const query = useQuery(universeQuery);
  if (!query.data) return <Page title={t("universe.title")}><Loaded query={query} skeleton={<Skeleton className="h-[34rem]" />}>{() => null}</Loaded></Page>;
  if (!subjectId) return <Sky data={query.data} />;
  const subject = query.data.subjects.find((item) => item.subject_id === subjectId);
  if (!subject) return <Page title={t("universe.title")} hideTitle><ErrorState error={new ApiError(404, { code: "not_found" })} /></Page>;
  return <Constellation key={subjectId} data={query.data} subject={subject} />;
}

function Legend() {
  const { t } = useTranslation();
  return (
    <ul aria-label={t("universe.legend")} className="flex flex-wrap gap-x-6 gap-y-1.5 text-sm text-chrome-muted">
      {STATES.map((state) => <li key={state} className="flex items-center gap-1.5" title={t(`common.stateHelp.${state}`)}><Star state={state} className="size-7" />{t(`common.state.${state}`)}</li>)}
    </ul>
  );
}

/** Every subject at once. Seven small skies on one night. */
function Sky({ data }: { data: Data }) {
  const { t } = useTranslation();
  const title = useTitle();
  const [params, setParams] = useSearchParams();
  const view = params.get("view") === "list" ? "list" : "map";
  return (
    <Page title={t("universe.title")} lead={t("universe.lead")}>
      <Tabs
        label={t("universe.title")} value={view} onChange={(key) => setParams(key === "list" ? { view: key } : {}, { replace: true })}
        tabs={[{ key: "map", label: t("universe.map") }, { key: "list", label: t("universe.list") }]}
      >
        {view === "list" ? <Listing data={data} /> : (
          <div className="night on-chrome relative overflow-hidden rounded-sheet p-4 text-chrome-ink sm:p-8">
            <StarDefs />
            <ul className="relative grid gap-3 sm:grid-cols-2 lg:grid-cols-12 lg:gap-y-6">
              {data.subjects.map((subject, index) => (
                <li key={subject.subject_id} className={cx("lg:col-span-3", index === 4 && "lg:col-start-2", index % 2 === 1 && "lg:translate-y-6")}>
                  <Go to={`/universe/${subject.subject_id}`} aria-label={`${title(subject.title)}. ${t("universe.mastered", { done: subject.mastered, total: subject.total })}`} className="group block rounded-card p-3 text-chrome-ink no-underline hover:bg-chrome-soft/60">
                    <Mini nodes={data.nodes.filter((node) => node.subject_id === subject.subject_id)} edges={data.edges} />
                    <span className="mt-1 block text-center text-lg font-semibold">{title(subject.title)}</span>
                    <span className="num block text-center text-sm text-chrome-muted">{t("universe.mastered", { done: subject.mastered, total: subject.total })}</span>
                  </Go>
                </li>
              ))}
            </ul>
            <div className="relative mt-8 border-t border-chrome-soft pt-4 lg:mt-14"><Legend /></div>
          </div>
        )}
      </Tabs>
    </Page>
  );
}

/** The outline of one constellation. The words are beside it, so it stays silent. */
function Mini({ nodes, edges }: { nodes: Node[]; edges: Data["edges"] }) {
  const sky = useMemo(() => constellation(nodes, edges), [nodes, edges]);
  const spot = (id: string) => {
    const star = sky.stars.find((item) => item.id === id);
    if (!star) return null;
    const shake = wobble(id);
    return { x: 200 - ((star.column + 0.5) / sky.columns) * 180 - 10 + shake.x * 7, y: 14 + ((star.row + 1) / sky.rows) * 84 + shake.y * 7 };
  };
  return (
    <div aria-hidden className="relative aspect-[2/1.1] ltr:-scale-x-100">
      <svg viewBox="0 0 200 110" className="absolute inset-0 size-full">
        {edges.map((edge) => {
          const a = spot(edge.from_id);
          const b = spot(edge.to_id);
          return a && b ? <line key={`${edge.from_id}${edge.to_id}${edge.kind}`} x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke="var(--chrome-muted)" strokeOpacity=".55" strokeWidth=".8" strokeDasharray={edge.kind === "related" ? "2 3" : undefined} /> : null;
        })}
      </svg>
      {nodes.map((node) => {
        const at = spot(node.id);
        return at ? <span key={node.id} className="absolute -translate-1/2 transition-transform duration-(--slow) group-hover:scale-115" style={{ left: `${at.x / 2}%`, top: `${at.y / 1.1}%` }}><Star state={node.mastery.state} className="size-9" /></span> : null;
      })}
    </div>
  );
}

function Listing({ data }: { data: Data }) {
  const { t } = useTranslation();
  const title = useTitle();
  return (
    <div className="grid gap-9">
      {data.subjects.map((subject) => (
        <section key={subject.subject_id}>
          <div className="mb-3 flex flex-wrap items-baseline justify-between gap-3">
            <h2 className="text-xl"><Go to={`/universe/${subject.subject_id}`} className="text-text no-underline hover:text-action-ink">{title(subject.title)}</Go></h2>
            <span className="num text-sm text-muted">{t("universe.mastered", { done: subject.mastered, total: subject.total })}</span>
          </div>
          <Rows nodes={data.nodes.filter((node) => node.subject_id === subject.subject_id)} />
        </section>
      ))}
    </div>
  );
}

function Rows({ nodes }: { nodes: Node[] }) {
  const { t } = useTranslation();
  const title = useTitle();
  if (!nodes.length) return <Empty compact title={t("universe.empty")} body={t("universe.emptyBody")} />;
  return (
    <ul className="grid gap-x-8 md:grid-cols-2">
      {nodes.map((node) => (
        <li key={node.id} className="border-b border-line">
          <Go to={`/concepts/${node.id}`} className="flex min-h-15 items-center gap-3.5 rounded-xs py-2 text-text no-underline hover:text-action-ink">
            <Lamp state={node.mastery.state} className="size-7" label={false} />
            <span className="min-w-0">
              <span className="block font-semibold">{title(node.title)}</span>
              <span className="text-sm text-muted">{t(`common.state.${node.mastery.state}`)}{node.mastery.state === "unseen" ? `، ${node.ready ? t("universe.ready") : t("universe.locked")}` : ""}</span>
            </span>
          </Go>
        </li>
      ))}
    </ul>
  );
}

function Constellation({ data, subject }: { data: Data; subject: Subject }) {
  const { t } = useTranslation();
  const title = useTitle();
  const [params, setParams] = useSearchParams();
  const view = params.get("view") === "list" ? "list" : "map";
  const [picked, setPicked] = useState<string | null>(null);
  const nodes = useMemo(() => data.nodes.filter((node) => node.subject_id === subject.subject_id), [data, subject]);
  const sky = useMemo(() => constellation(nodes, data.edges), [nodes, data]);
  const ids = new Set(nodes.map((node) => node.id));
  const chosen = nodes.find((node) => node.id === picked);
  const counts = { mastered: subject.mastered, review: subject.review, learning: subject.learning, weak: subject.weak, unseen: subject.unseen };
  const touches = (edge: Data["edges"][number]) => edge.from_id === picked || edge.to_id === picked;
  return (
    <Page
      title={title(subject.title)} lead={<span dir="auto">{subject.summary}</span>}
      eyebrow={<Go to="/universe" className="tap inline-flex items-center gap-1.5 text-action-ink"><ArrowRight aria-hidden className="size-4 ltr:-scale-x-100" />{t("universe.back")}</Go>}
    >
      <div className="grid gap-6 lg:grid-cols-[14rem_minmax(0,1fr)] xl:grid-cols-[17rem_minmax(0,1fr)]">
        <aside className="grid content-start gap-5 sm:grid-cols-[11rem_minmax(0,1fr)] lg:grid-cols-1">
          <div className="relative aspect-[24/34] overflow-hidden rounded-t-full rounded-b-card shadow-lift">
            <Niche code={subject.code} stage={subject.stage} name="niche" className="absolute inset-x-0 -top-[10%] h-[118%] w-full max-w-none object-cover" />
          </div>
          <div className="grid content-start gap-4">
            <div>
              <Spread counts={counts} />
              <p className="num mt-2 text-sm text-muted">{t("universe.mastered", { done: subject.mastered, total: subject.total })}</p>
            </div>
            <nav aria-label={title(subject.title)} className="-ms-3 grid">
              <ButtonLink tone="plain" size="sm" className="justify-start" icon={LibraryBig} to={`/library?subject=${subject.subject_id}`}>{t("universe.files")}</ButtonLink>
              <ButtonLink tone="plain" size="sm" className="justify-start" icon={FilePenLine} to={`/exams?subject=${subject.subject_id}`}>{t("universe.exams")}</ButtonLink>
              <ButtonLink tone="plain" size="sm" className="justify-start" icon={ListTree} to={`/memory/mindmap/${subject.subject_id}`}>{t("universe.maps")}</ButtonLink>
              {subject.lab_id ? <ButtonLink tone="plain" size="sm" className="justify-start" icon={FlaskConical} to={labPath(subject.lab_id)}>{t(`common.lab.${subject.lab_id as "network"}`)}</ButtonLink> : null}
            </nav>
          </div>
        </aside>
        <div className="min-w-0">
          <Tabs
            label={title(subject.title)} value={view} onChange={(key) => setParams(key === "list" ? { view: key } : {}, { replace: true })}
            tabs={[{ key: "map", label: t("universe.map") }, { key: "list", label: t("universe.list") }]}
          >
            {view === "list" ? <Rows nodes={nodes} /> : nodes.length ? (
              <div className="night on-chrome @container relative overflow-hidden rounded-sheet px-3 py-7 text-chrome-ink sm:px-6">
                <StarDefs />
                <Wired
                  className={cx("flow-grid min-h-96", sky.columns <= 3 ? "flow-few" : sky.columns === 4 ? "flow-some" : "flow-many")}
                  wires={data.edges.filter((edge) => ids.has(edge.from_id) && ids.has(edge.to_id)).map((edge) => ({ from: edge.from_id, to: edge.to_id, tone: picked && touches(edge) ? "now" : "seen", plain: edge.kind === "related" }))}
                >
                  {sky.stars.map((star) => {
                    const node = nodes.find((item) => item.id === star.id);
                    if (!node) return null;
                    return (
                      <button
                        key={node.id} type="button" data-part={node.id} aria-pressed={node.id === picked}
                        aria-label={t("universe.star", { title: title(node.title), state: t(`common.state.${node.mastery.state}`) })}
                        onClick={() => setPicked(node.id)}
                        className={cx("flow-node group flex min-h-24 flex-col items-center justify-center gap-0.5 rounded-card p-2 text-center", node.id === picked ? "bg-chrome-soft" : "hover:bg-chrome-soft/60")}
                        style={{ "--c": star.column + 1, "--r": `${star.row + 1} / span 2` } as React.CSSProperties}
                      >
                        <Star state={node.mastery.state} className="size-12 transition-transform duration-(--normal) group-hover:scale-110" />
                        <span className="text-sm leading-snug font-semibold">{title(node.title)}</span>
                      </button>
                    );
                  })}
                </Wired>
                <div className="mt-6 border-t border-chrome-soft pt-4"><Legend /></div>
              </div>
            ) : <Empty title={t("universe.empty")} body={t("universe.emptyBody")} />}
          </Tabs>
        </div>
      </div>
      <Dialog open={Boolean(chosen)} onClose={() => setPicked(null)} title={chosen ? title(chosen.title) : ""}>
        {chosen ? <Details node={chosen} data={data} onPick={setPicked} /> : null}
      </Dialog>
    </Page>
  );
}

function Details({ node, data, onPick }: { node: Node; data: Data; onPick: (id: string) => void }) {
  const { t } = useTranslation();
  const title = useTitle();
  const format = useFormat();
  const group = (kind: "needs" | "leads" | "related") =>
    data.edges.flatMap((edge) => {
      const other = kind === "needs" ? (edge.kind === "prerequisite" && edge.to_id === node.id ? edge.from_id : null)
        : kind === "leads" ? (edge.kind === "prerequisite" && edge.from_id === node.id ? edge.to_id : null)
          : edge.kind === "related" ? (edge.from_id === node.id ? edge.to_id : edge.to_id === node.id ? edge.from_id : null) : null;
      const found = other ? data.nodes.find((item) => item.id === other) : undefined;
      return found ? [{ node: found, reason: edge.reason }] : [];
    });
  return (
    <div className="grid gap-5 pb-3">
      <div className="flex items-center gap-3">
        <Lamp state={node.mastery.state} className="size-9" />
        <div>
          <p className="font-semibold">{t(`common.state.${node.mastery.state}`)}</p>
          <p className="text-sm text-muted">{node.mastery.state === "unseen" ? (node.ready ? t("universe.ready") : t("universe.locked")) : t(`common.stateHelp.${node.mastery.state}`)}</p>
        </div>
      </div>
      <p className="flex flex-wrap items-center gap-3 text-sm text-muted">{t("concept.minutes", { duration: format.duration(node.minutes) })}<DemoTag show={node.synthetic} /></p>
      {(["needs", "leads", "related"] as const).map((kind) => {
        const items = group(kind);
        return items.length ? (
          <section key={kind}>
            <h3 className="mb-1 text-sm text-muted">{t(`universe.${kind}`)}</h3>
            <ul className="grid gap-1">
              {items.map((item) => (
                <li key={item.node.id}>
                  {item.node.subject_id === node.subject_id
                    ? <Button tone="plain" size="sm" className="-ms-3" onClick={() => onPick(item.node.id)}>{title(item.node.title)}</Button>
                    : <ButtonLink tone="plain" size="sm" className="-ms-3" to={`/concepts/${item.node.id}`}>{title(item.node.title)}</ButtonLink>}
                  <p dir="auto" className="text-sm text-muted"><Mixed>{item.reason}</Mixed></p>
                </li>
              ))}
            </ul>
          </section>
        ) : null;
      })}
      <div className="flex flex-wrap gap-3 border-t border-line pt-4">
        <ButtonLink tone="primary" icon={BookOpenText} to={studyPath(node.id)}>{t("universe.study")}</ButtonLink>
        <ButtonLink to={`/concepts/${node.id}`}>{t("universe.open")}</ButtonLink>
      </div>
    </div>
  );
}

