import { useQuery } from "@tanstack/react-query";
import { AlarmClock, AppWindow, Archive, CalendarDays, Footprints, LampDesk, LibraryBig, Monitor, PanelTop, Plus, Trash2, type LucideIcon } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { api, ok, type Schemas } from "@/api/client";
import { queries, useAction } from "@/api/query";
import { Button, Go, IconButton } from "@/ds/button";
import { Dialog } from "@/ds/dialog";
import { Field, Select, Textarea, useFieldError } from "@/ds/field";
import { Loaded, Page, Skeleton } from "@/ds/layout";
import { ConceptSelect, SubjectSelect } from "@/features/shared/pick";
import { useFormat, useTitle } from "@/i18n/format";
import { palaceQuery } from "./data";

type Locus = Schemas["LocusView"];
type Place = Locus["place"];
export const PLACES: readonly { key: Place; icon: LucideIcon }[] = [
  { key: "window", icon: AppWindow }, { key: "desk", icon: LampDesk }, { key: "computer", icon: Monitor }, { key: "whiteboard", icon: PanelTop },
  { key: "library", icon: LibraryBig }, { key: "cabinet", icon: Archive }, { key: "clock", icon: AlarmClock }, { key: "calendar", icon: CalendarDays },
];
const SPOTS = [0, 1, 2, 3, 4, 5];

export function Component() {
  const { t } = useTranslation();
  const query = useQuery(palaceQuery);
  const [draft, setDraft] = useState<{ place: Place; position: number } | null>(null);
  const [walking, setWalking] = useState(false);
  const loci = query.data?.loci ?? [];
  const inOrder = PLACES.flatMap(({ key }) => loci.filter((item) => item.place === key));
  const free = (place: Place) => SPOTS.find((spot) => !loci.some((item) => item.place === place && item.position === spot)) ?? 0;
  return (
    <Page
      title={t("palace.title")} lead={t("memory.palaceLead")}
      eyebrow={<Go to="/memory?tab=palace" className="tap inline-flex items-center text-action-ink">{t("memory.title")}</Go>}
      actions={
        <>
          <Button icon={Plus} onClick={() => setDraft({ place: "desk", position: free("desk") })}>{t("palace.addAny")}</Button>
          <Button tone="primary" icon={Footprints} disabled={loci.length < 2} title={loci.length < 2 ? t("palace.needTwo") : undefined} onClick={() => setWalking(true)}>{t("palace.walk")}</Button>
        </>
      }
    >
      <Loaded query={query} skeleton={<Skeleton className="h-96" />}>
        {() => (
          <ol className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
            {PLACES.map(({ key, icon: Icon }) => {
              const here = loci.filter((item) => item.place === key);
              return (
                <li key={key} className="paper flex flex-col rounded-t-[7rem] rounded-b-card px-5 pt-9 pb-5">
                  <Icon aria-hidden className="mx-auto size-10 text-accent-ink" strokeWidth={1.2} />
                  <h2 className="mt-2 text-center text-lg">{t(`palace.place.${key}`)}</h2>
                  <ul className="mt-3 grid flex-1 content-start gap-3">
                    {here.map((item) => <Standing key={item.id} locus={item} />)}
                    {here.length ? null : <li className="text-center text-sm text-muted">{t("palace.empty")}</li>}
                  </ul>
                  {here.length < SPOTS.length ? <Button tone="plain" size="sm" icon={Plus} className="mt-3 self-center" onClick={() => setDraft({ place: key, position: free(key) })}>{t("palace.add")}</Button> : null}
                </li>
              );
            })}
          </ol>
        )}
      </Loaded>
      {draft ? <Put draft={draft} loci={loci} onClose={() => setDraft(null)} /> : null}
      {walking ? <Walk loci={inOrder} onClose={() => setWalking(false)} /> : null}
    </Page>
  );
}

function Standing({ locus }: { locus: Locus }) {
  const { t } = useTranslation();
  const title = useTitle();
  const remove = useAction((locus_id: string) => ok(api.DELETE("/api/v1/memory/palace/{locus_id}", { params: { path: { locus_id } } })), { keep: true, then: () => void queries.invalidateQueries({ queryKey: palaceQuery.queryKey }) });
  return (
    <li className="group flex items-start justify-between gap-1 border-t border-line pt-3">
      <div className="min-w-0">
        <Go to={`/concepts/${locus.concept.id}`} className="font-semibold text-text no-underline hover:text-action-ink">{title(locus.concept.title)}</Go>
        <p dir="auto" className="text-sm text-muted">{locus.image}</p>
      </div>
      <IconButton icon={Trash2} label={`${t("palace.remove")}: ${title(locus.concept.title)}`} disabled={remove.isPending} onClick={() => remove.mutate(locus.id)} />
    </li>
  );
}

function Put({ draft, loci, onClose }: { draft: { place: Place; position: number }; loci: Locus[]; onClose: () => void }) {
  const { t } = useTranslation();
  const format = useFormat();
  const title = useTitle();
  const [form, setForm] = useState({ ...draft, subject: "", concept: "", image: "" });
  const save = useAction((body: Schemas["LocusPut"]) => ok(api.PUT("/api/v1/memory/palace", { body })), {
    keep: true, done: t("palace.saved"), then: (next) => { queries.setQueryData(palaceQuery.queryKey, next); onClose(); },
  });
  const field = useFieldError(save.error);
  const ready = form.concept && form.image.trim().length >= 3;
  return (
    <Dialog
      open onClose={onClose} title={t("palace.addAny")}
      footer={<><Button onClick={onClose}>{t("common.do.cancel")}</Button><Button tone="primary" busy={save.isPending} disabled={!ready} onClick={() => save.mutate({ place: form.place, position: form.position, concept_id: form.concept, image: form.image.trim() })}>{t("palace.save")}</Button></>}
    >
      <div className="grid gap-5">
        <div className="grid gap-5 sm:grid-cols-2">
          <SubjectSelect label={t("study.subject")} value={form.subject} onChange={(subject) => setForm({ ...form, subject, concept: "" })} />
          <ConceptSelect label={t("study.concept")} subject={form.subject} value={form.concept} onChange={(concept) => setForm({ ...form, concept })} />
          <Field label={t("palace.where")}>
            <Select value={form.place} onChange={(event) => setForm({ ...form, place: event.target.value as Place })}>{PLACES.map(({ key }) => <option key={key} value={key}>{t(`palace.place.${key}`)}</option>)}</Select>
          </Field>
          <Field label={t("palace.position")}>
            <Select value={form.position} onChange={(event) => setForm({ ...form, position: Number(event.target.value) })}>
              {SPOTS.map((spot) => {
                const taken = loci.find((item) => item.place === form.place && item.position === spot);
                return <option key={spot} value={spot}>{format.number(spot + 1)}{taken ? ` (${title(taken.concept.title)})` : ""}</option>;
              })}
            </Select>
          </Field>
        </div>
        <Field label={t("palace.image")} hint={t("palace.imageHint")} error={field("image")}><Textarea rows={3} maxLength={1000} value={form.image} onChange={(event) => setForm({ ...form, image: event.target.value })} /></Field>
      </div>
    </Dialog>
  );
}

/** The walk is itself a recall: the place and the picture come first, the concept only when asked for. */
function Walk({ loci, onClose }: { loci: Locus[]; onClose: () => void }) {
  const { t } = useTranslation();
  const title = useTitle();
  const format = useFormat();
  const [at, setAt] = useState(0);
  const [open, setOpen] = useState(false);
  const here = loci[at];
  const Icon = PLACES.find((place) => place.key === here?.place)?.icon ?? Footprints;
  return (
    <Dialog open onClose={onClose} title={t("palace.walk")}>
      {here ? (
        <div key={at} className="stage grid justify-items-center gap-4 py-4 text-center">
          <p className="num text-sm text-muted">{t("common.of", { done: at + 1, total: loci.length })}</p>
          <Icon aria-hidden className="size-16 text-accent-ink" strokeWidth={1} />
          <h3 className="text-2xl font-light">{t("palace.spot", { place: t(`palace.place.${here.place}`), number: format.number(here.position + 1) })}</h3>
          <p dir="auto" className="max-w-md text-lg">{here.image}</p>
          <p aria-live="polite" className="min-h-10 text-xl font-semibold text-accent-ink">{open ? title(here.concept.title) : ""}</p>
          {open
            ? <Button autoFocus tone="primary" size="lg" onClick={() => { setAt(at + 1); setOpen(false); }}>{t("palace.nextSpot")}</Button>
            : <Button autoFocus tone="primary" size="lg" onClick={() => setOpen(true)}>{t("palace.reveal")}</Button>}
          {at === 0 && !open ? <p className="text-sm text-muted">{t("palace.walkBody")}</p> : null}
        </div>
      ) : (
        <div className="stage grid justify-items-center gap-3 py-8 text-center">
          <h3 className="text-2xl font-light">{t("palace.endWalk")}</h3>
          <p className="text-muted">{t("palace.endWalkBody", { total: t("common.unit.concepts", { count: loci.length }) })}</p>
          <Button tone="primary" onClick={onClose}>{t("common.do.close")}</Button>
        </div>
      )}
    </Dialog>
  );
}
