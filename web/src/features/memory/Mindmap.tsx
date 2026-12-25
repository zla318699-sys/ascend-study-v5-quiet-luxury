import { useQuery } from "@tanstack/react-query";
import { BookOpenText, LayoutGrid, Move, Pencil, Plus, Trash2, ZoomIn, ZoomOut } from "lucide-react";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams, useSearchParams } from "react-router";
import { api, ok, type Schemas } from "@/api/client";
import { subjectQuery, universeQuery } from "@/api/queries";
import { queries, useAction } from "@/api/query";
import { Button, ButtonLink, Go, IconButton } from "@/ds/button";
import { Confirm, Dialog } from "@/ds/dialog";
import { Field, Input, Select, useFieldError } from "@/ds/field";
import { Empty, Loaded, Page, Skeleton } from "@/ds/layout";
import { Lamp } from "@/ds/mastery";
import { Tabs } from "@/ds/tabs";
import { ConceptSelect } from "@/features/shared/pick";
import { useTitle } from "@/i18n/format";
import { mindmapQuery } from "./data";
import { Canvas } from "./map/Canvas";
import { below } from "./map/layout";

type Node = Schemas["MindmapNodeView"];
type Draft = { node: Node | null; parent: string };

export function Component() {
  const { t } = useTranslation();
  const title = useTitle();
  const { subjectId = "" } = useParams();
  const subject = useQuery(subjectQuery(subjectId));
  const map = useQuery(mindmapQuery(subjectId));
  const name = title(subject.data?.subject.title);
  return (
    <Page
      title={name ? t("mindmap.title", { title: name }) : t("memory.tab.maps")} width="full"
      eyebrow={<Go to="/memory?tab=maps" className="tap inline-flex items-center text-action-ink">{t("mindmap.back")}</Go>}
    >
      <Loaded query={map} skeleton={<Skeleton className="h-[60dvh]" />}>
        {({ nodes }) => <Editor key={subjectId} subject={subjectId} name={name} nodes={nodes} />}
      </Loaded>
    </Page>
  );
}

function Editor({ subject, name, nodes }: { subject: string; name: string; nodes: Node[] }) {
  const { t } = useTranslation();
  const [params, setParams] = useSearchParams();
  const view = params.get("view") === "outline" ? "outline" : "map";
  const universe = useQuery(universeQuery);
  const states = useMemo(() => new Map(universe.data?.nodes.map((node) => [node.id, node.mastery.state])), [universe.data]);
  const [picked, setPicked] = useState<string | null>(null);
  const [moving, setMoving] = useState<string | null>(null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [removing, setRemoving] = useState<Node | null>(null);
  const [zoom, setZoom] = useState(1);
  const key = mindmapQuery(subject).queryKey;
  const reload = () => void queries.invalidateQueries({ queryKey: key });
  const patch = useAction(({ id, ...body }: Schemas["MindmapNodeUpdate"] & { id: string }) => ok(api.PATCH("/api/v1/memory/mindmap/{node_id}", { params: { path: { node_id: id } }, body })), { keep: true, then: reload, failed: reload });
  const remove = useAction((node_id: string) => ok(api.DELETE("/api/v1/memory/mindmap/{node_id}", { params: { path: { node_id } } })), {
    keep: true, done: t("common.removed"), then: () => { setRemoving(null); setPicked(null); reload(); },
  });
  const tidy = useAction(
    async () => {
      for (const node of nodes.filter((item) => item.x !== null || item.y !== null))
        await ok(api.PATCH("/api/v1/memory/mindmap/{node_id}", { params: { path: { node_id: node.id } }, body: { x: null, y: null } }));
    },
    { keep: true, then: reload, failed: reload },
  );
  const place = (id: string, spot: { x: number; y: number }) => {
    const [x, y] = [Math.round(spot.x), Math.round(spot.y)];
    queries.setQueryData(key, (now) => now && { ...now, nodes: now.nodes.map((node) => (node.id === id ? { ...node, x, y } : node)) });
    setMoving(null);
    patch.mutate({ id, x, y });
  };
  const chosen = nodes.find((node) => node.id === picked);
  const add = (parent = "") => setDraft({ node: null, parent });
  return (
    <>
      <Tabs
        label={name} value={view} onChange={(next) => setParams(next === "outline" ? { view: next } : {}, { replace: true })}
        tabs={[{ key: "map", label: t("mindmap.map") }, { key: "outline", label: t("mindmap.outline") }]}
      >
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <Button tone="primary" size="sm" icon={Plus} onClick={() => add(chosen?.id)}>{chosen ? t("mindmap.addUnder", { label: chosen.label }) : t("mindmap.addRoot")}</Button>
          {chosen ? (
            <>
              <Button size="sm" icon={Pencil} onClick={() => setDraft({ node: chosen, parent: chosen.parent_id ?? "" })}>{t("mindmap.edit")}</Button>
              {view === "map" ? <Button size="sm" icon={Move} aria-pressed={moving === chosen.id} onClick={() => setMoving(moving ? null : chosen.id)}>{t("mindmap.move")}</Button> : null}
              <Button size="sm" tone="danger" icon={Trash2} onClick={() => setRemoving(chosen)}>{t("mindmap.remove")}</Button>
              {chosen.concept_id ? <ButtonLink size="sm" tone="plain" icon={BookOpenText} to={`/concepts/${chosen.concept_id}`}>{t("mindmap.open")}</ButtonLink> : null}
            </>
          ) : null}
          {view === "map" ? (
            <span className="ms-auto flex items-center">
              {nodes.some((node) => node.x !== null) ? <Button tone="plain" size="sm" icon={LayoutGrid} busy={tidy.isPending} onClick={() => tidy.mutate()}>{t("mindmap.tidy")}</Button> : null}
              <IconButton icon={ZoomOut} label={t("mindmap.zoomOut")} disabled={zoom <= 0.55} onClick={() => setZoom(zoom - 0.15)} />
              <IconButton icon={ZoomIn} label={t("mindmap.zoomIn")} disabled={zoom >= 1.6} onClick={() => setZoom(zoom + 0.15)} />
            </span>
          ) : null}
        </div>
        {!nodes.length ? <Empty title={t("mindmap.empty")} body={t("mindmap.emptyBody")} action={<Button tone="primary" onClick={() => add()}>{t("mindmap.add")}</Button>} /> : view === "map" ? (
          <>
            <Canvas nodes={nodes} center={name} states={states} picked={picked} moving={moving} zoom={zoom} onPick={setPicked} onPlace={place} className="h-[min(44rem,66dvh)]" />
            <p role="status" className="mt-2 text-sm text-muted">{moving ? t("mindmap.moving") : t("mindmap.help")}</p>
          </>
        ) : <Outline nodes={nodes} parent={null} states={states} picked={picked} onPick={setPicked} />}
      </Tabs>
      {draft ? <NodeForm key={draft.node?.id ?? draft.parent} draft={draft} subject={subject} nodes={nodes} onClose={() => setDraft(null)} onSaved={(id) => { setDraft(null); setPicked(id); reload(); }} /> : null}
      <Confirm
        open={Boolean(removing)} danger onClose={() => setRemoving(null)} title={t("mindmap.removeTitle", { label: removing?.label ?? "" })}
        body={t("mindmap.removeBody", { count: removing ? below(nodes, removing.id).length : 0 })} action={t("mindmap.remove")} busy={remove.isPending}
        onConfirm={() => removing && remove.mutate(removing.id)}
      />
    </>
  );
}

function Outline({ nodes, parent, states, picked, onPick }: {
  nodes: Node[]; parent: string | null; states: Map<string, Schemas["MasteryView"]["state"]>; picked: string | null; onPick: (id: string | null) => void;
}) {
  const ids = new Set(nodes.map((node) => node.id));
  const items = nodes.filter((node) => (node.parent_id && ids.has(node.parent_id) ? node.parent_id : null) === parent);
  if (!items.length) return null;
  return (
    <ul className={parent ? "tree-branch" : "grid gap-3"}>
      {items.map((node) => {
        const state = node.concept_id ? states.get(node.concept_id) : undefined;
        return (
          <li key={node.id} className={parent ? "tree-leaf" : undefined}>
            <button
              type="button" aria-pressed={picked === node.id} onClick={() => onPick(picked === node.id ? null : node.id)}
              className={`inline-flex min-h-11 items-center gap-2.5 rounded-control border px-4 py-2 text-start ${picked === node.id ? "border-action bg-action-soft" : "border-line bg-raised hover:border-edge"}`}
            >
              {state ? <Lamp state={state} className="size-5" /> : null}
              <span dir="auto" className="font-semibold">{node.label}</span>
              {node.link_label ? <span dir="auto" className="text-sm text-muted">{node.link_label}</span> : null}
            </button>
            <Outline nodes={nodes} parent={node.id} states={states} picked={picked} onPick={onPick} />
          </li>
        );
      })}
    </ul>
  );
}

function NodeForm({ draft, subject, nodes, onClose, onSaved }: { draft: Draft; subject: string; nodes: Node[]; onClose: () => void; onSaved: (id: string) => void }) {
  const { t } = useTranslation();
  const title = useTitle();
  const { node } = draft;
  const outline = useQuery(subjectQuery(subject));
  const [form, setForm] = useState({ label: node?.label ?? "", parent: draft.parent, link: node?.link_label ?? "", concept: node?.concept_id ?? "" });
  const banned = new Set(node ? [node.id, ...below(nodes, node.id)] : []);
  const save = useAction(
    () => {
      const shared = { label: form.label.trim(), parent_id: form.parent || null, link_label: form.link.trim() || null };
      return node
        ? ok(api.PATCH("/api/v1/memory/mindmap/{node_id}", { params: { path: { node_id: node.id } }, body: shared }))
        : ok(api.POST("/api/v1/memory/mindmap", { body: { ...shared, subject_id: subject, concept_id: form.concept || null } }));
    },
    { keep: true, then: (saved) => onSaved(saved.id) },
  );
  const field = useFieldError(save.error);
  const pick = (concept: string) => {
    const known = outline.data?.chapters.flatMap((chapter) => chapter.concepts).find((item) => item.id === concept);
    setForm({ ...form, concept, label: form.label || title(known?.title) });
  };
  return (
    <Dialog
      open onClose={onClose} title={node ? t("mindmap.edit") : t("mindmap.add")}
      footer={<><Button onClick={onClose}>{t("common.do.cancel")}</Button><Button tone="primary" busy={save.isPending} disabled={!form.label.trim()} onClick={() => save.mutate()}>{t("common.do.save")}</Button></>}
    >
      <form className="grid gap-5" onSubmit={(event) => { event.preventDefault(); if (form.label.trim()) save.mutate(); }}>
        <Field label={t("mindmap.label")} error={field("label")}><Input autoFocus maxLength={80} value={form.label} onChange={(event) => setForm({ ...form, label: event.target.value })} /></Field>
        {node ? null : <ConceptSelect label={t("mindmap.concept")} all={t("mindmap.noConcept")} subject={subject} value={form.concept} onChange={pick} />}
        <Field label={t("mindmap.parent")} error={field("parent_id")}>
          <Select value={form.parent} onChange={(event) => setForm({ ...form, parent: event.target.value })}>
            <option value="">{t("mindmap.root")}</option>
            {nodes.filter((item) => !banned.has(item.id)).map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
          </Select>
        </Field>
        <Field label={t("mindmap.link")} optional hint={t("session.map.linkHint")}><Input maxLength={60} value={form.link} onChange={(event) => setForm({ ...form, link: event.target.value })} /></Field>
        <button type="submit" hidden />
      </form>
    </Dialog>
  );
}
