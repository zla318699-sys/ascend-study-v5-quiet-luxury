import { useQuery } from "@tanstack/react-query";
import { useMemo, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { api, ok, type Schemas } from "@/api/client";
import { queries, useAction } from "@/api/query";
import { settingsQuery, useMe } from "@/api/session";
import { PALETTES, useLook, useMode, type Look } from "@/app/appearance";
import { useSaveLook } from "@/app/shell/look";
import { Button, ButtonLink } from "@/ds/button";
import { cx } from "@/ds/cx";
import { Choices, Field, Input, RangeInput, Select, Switch } from "@/ds/field";
import { Loaded, Page, Panel, Skeleton } from "@/ds/layout";
import { toast } from "@/ds/toast";
import tokens from "@/ds/tokens.json";
import { useFormat } from "@/i18n/format";

type Settings = Required<Schemas["UserSettings"]>;
const LADDER = [1, 4, 7, 14, 30, 60];

export function Component() {
  const { t } = useTranslation();
  const { role, many } = useMe();
  const query = useQuery(settingsQuery);
  return (
    <Page title={t("settings.title")} lead={t("settings.lead")}>
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <Appearance />
        <Scenes />
        {role === "student" ? <Loaded query={query} skeleton={<Skeleton className="h-96" />}>{(data) => <Study key={JSON.stringify(data.review_intervals)} data={data as Settings} />}</Loaded> : null}
        <Panel title={t("settings.account")}>
          <div className="grid gap-5">
            {query.data ? <Zone data={query.data as Settings} /> : null}
            <div className="flex flex-wrap gap-3">
              <ButtonLink to="/password">{t("settings.password")}</ButtonLink>
              {many ? <ButtonLink to="/workspaces">{t("settings.switch")}</ButtonLink> : null}
              <ButtonLink to="/install">{t("settings.install")}</ButtonLink>
            </div>
          </div>
        </Panel>
      </div>
    </Page>
  );
}

function Row({ title, help, children }: { title: string; help?: string; children: ReactNode }) {
  return <div className="grid gap-2 border-t border-line pt-5 first:border-0 first:pt-0"><p className="font-semibold">{title}</p>{help ? <p className="-mt-1.5 text-sm text-muted">{help}</p> : null}{children}</div>;
}

function Appearance() {
  const { t } = useTranslation();
  const look = useLook();
  const mode = useMode();
  const save = useSaveLook();
  const pick = <Key extends keyof Look>(key: Key) => (value: Look[Key]) => save({ [key]: value } as Partial<Look>);
  return (
    <Panel title={t("settings.look")}>
      <div className="grid gap-5">
        <fieldset>
          <legend className="mb-2.5 font-semibold">{t("settings.palette")}</legend>
          <div className="grid grid-cols-2 gap-3 xs:grid-cols-3">
            {PALETTES.map((palette) => {
              const face = tokens[palette][mode];
              const on = look.palette === palette;
              return (
                <label key={palette} className={cx("relative cursor-pointer overflow-hidden rounded-t-full rounded-b-control border-2 has-focus-visible:outline-[2.5px] has-focus-visible:outline-offset-2 has-focus-visible:outline-focus", on ? "border-action" : "border-line hover:border-edge")} style={{ background: face.canvas }}>
                  <input type="radio" name="palette" className="absolute size-px opacity-0" checked={on} onChange={() => save({ palette })} />
                  <span aria-hidden className="block px-3 pt-6">
                    <span className="mx-auto block h-14 w-10 rounded-t-full" style={{ background: face.chrome }}><span className="mx-auto block h-14 w-4 pt-6"><span className="block size-4 rounded-full" style={{ background: tokens[palette].glow, boxShadow: `0 0 14px ${tokens[palette].glow}` }} /></span></span>
                    <span className="mt-2 flex justify-center gap-1">{tokens[palette].source.map((colour) => <span key={colour} className="size-3.5 rounded-full border border-black/10" style={{ background: colour }} />)}</span>
                  </span>
                  <span className="block px-2 pt-2 pb-3 text-center text-sm font-semibold" style={{ color: face.tokens.text }}>{t(`shell.palette.${palette}`)}</span>
                </label>
              );
            })}
          </div>
        </fieldset>
        <Row title={t("settings.theme")}><Choices silent legend={t("settings.theme")} value={look.theme} onChange={pick("theme")} options={(["light", "dark", "system"] as const).map((item) => ({ value: item, label: t(`shell.theme.${item}`) }))} /></Row>
        <Row title={t("settings.motion")}><Choices silent legend={t("settings.motion")} value={look.motion} onChange={pick("motion")} options={(["system", "full", "reduced"] as const).map((item) => ({ value: item, label: t(`settings.motionOf.${item}`) }))} /></Row>
        <Row title={t("settings.language")}><Choices silent legend={t("settings.language")} value={look.locale} onChange={pick("locale")} options={[{ value: "ar", label: "العربية" }, { value: "en", label: "English" }]} /></Row>
        <Row title={t("settings.digits")}><Choices silent legend={t("settings.digits")} value={look.digits} onChange={pick("digits")} options={(["latin", "arabic"] as const).map((item) => ({ value: item, label: item === "latin" ? "123" : "١٢٣" }))} /></Row>
      </div>
    </Panel>
  );
}

function Scenes() {
  const { t } = useTranslation();
  const { role } = useMe();
  const look = useLook();
  const save = useSaveLook();
  return (
    <Panel title={t("settings.scenes")}>
      <div className="grid gap-5">
        <Row title={t("settings.graphics")} help={t("settings.graphicsHelp")}>
          <Choices silent legend={t("settings.graphics")} value={look.graphics} onChange={(graphics) => save({ graphics })} options={(["auto", "lite", "balanced", "ultra"] as const).map((item) => ({ value: item, label: t(`settings.graphicsOf.${item}`) }))} />
        </Row>
        <div className="grid gap-4 border-t border-line pt-5">
          <Switch label={t("settings.labels")} hint={t("settings.labelsHelp")} checked={look.pinned_labels} onChange={(pinned_labels) => save({ pinned_labels })} />
          {role === "student" ? (
            <>
              <Switch label={t("settings.room")} hint={t("settings.roomHelp")} checked={look.room_scene} onChange={(room_scene) => save({ room_scene })} />
              <Switch label={t("settings.novaOn")} hint={t("settings.novaHelp")} checked={look.nova_enabled} onChange={(nova_enabled) => save({ nova_enabled })} />
            </>
          ) : null}
        </div>
      </div>
    </Panel>
  );
}

function useSettings() {
  const { t } = useTranslation();
  return useAction((body: Settings) => ok(api.PUT("/api/v1/settings", { body })), {
    then: (saved) => { queries.setQueryData(settingsQuery.queryKey, saved); toast.show(t("common.saved")); },
  });
}

function Zone({ data }: { data: Settings }) {
  const { t } = useTranslation();
  const save = useSettings();
  const zones = useMemo(() => [...new Set([data.time_zone, "Africa/Cairo", ...Intl.supportedValuesOf("timeZone")])], [data.time_zone]);
  return (
    <Field label={t("settings.zone")} hint={t("settings.zoneHelp")}>
      <Select dir="ltr" value={data.time_zone} disabled={save.isPending} onChange={(event) => save.mutate({ ...data, time_zone: event.target.value })}>{zones.map((zone) => <option key={zone} value={zone}>{zone.replaceAll("_", " ")}</option>)}</Select>
    </Field>
  );
}

function Study({ data }: { data: Settings }) {
  const { t } = useTranslation();
  const format = useFormat();
  const save = useSettings();
  const [form, setForm] = useState({ daily_minutes: data.daily_minutes, session_minutes: data.session_minutes, break_minutes: data.break_minutes, review_intervals: data.review_intervals });
  const grows = form.review_intervals.every((day, index) => day >= 1 && day <= 180 && day > (form.review_intervals[index - 1] ?? 0));
  const dirty = (Object.keys(form) as (keyof typeof form)[]).some((key) => JSON.stringify(form[key]) !== JSON.stringify(data[key]));
  return (
    <Panel title={t("settings.study")}>
      <div className="grid gap-6">
        <Field label={t("settings.mode")}>
          <Select value={data.study_mode} disabled={save.isPending} onChange={(event) => save.mutate({ ...data, study_mode: event.target.value as Settings["study_mode"] })}>
            {(["focus", "explore", "revision", "relaxed", "challenge", "exam"] as const).map((mode) => <option key={mode} value={mode}>{t(`common.mode.${mode}`)}</option>)}
          </Select>
        </Field>
        <div>
          <RangeInput label={t("settings.daily")} min={20} max={600} step={10} value={form.daily_minutes} onChange={(daily_minutes) => setForm({ ...form, daily_minutes })} show={format.duration(form.daily_minutes)} />
          <p className="text-sm text-muted">{t("settings.dailyHelp")}</p>
        </div>
        <RangeInput label={t("settings.session")} min={10} max={90} step={5} value={form.session_minutes} onChange={(session_minutes) => setForm({ ...form, session_minutes })} show={format.duration(form.session_minutes)} />
        <RangeInput label={t("settings.rest")} min={5} max={30} step={5} value={form.break_minutes} onChange={(break_minutes) => setForm({ ...form, break_minutes })} show={format.duration(form.break_minutes)} />
        <fieldset>
          <legend className="font-semibold">{t("settings.memory")}</legend>
          <p className="mb-3 text-sm text-muted">{t("settings.memoryHelp")}</p>
          <div className="grid grid-cols-3 gap-3 sm:grid-cols-6">
            {form.review_intervals.map((day, index) => (
              <Input
                key={index} type="number" min={1} max={180} dir="ltr" className="num px-2 text-center" aria-label={t("settings.memoryStep", { step: index + 1 })} aria-invalid={!grows || undefined}
                value={day || ""} onChange={(event) => setForm({ ...form, review_intervals: form.review_intervals.map((old, at) => (at === index ? Number(event.target.value) : old)) })}
              />
            ))}
          </div>
          {grows ? null : <p role="alert" className="mt-2 text-sm text-bad">{t("settings.memoryOrder")}</p>}
          <Button tone="plain" size="sm" className="-ms-3 mt-1" onClick={() => setForm({ ...form, review_intervals: LADDER })}>{t("settings.memoryReset")}</Button>
        </fieldset>
        <div><Button tone="primary" busy={save.isPending} disabled={!dirty || !grows} onClick={() => save.mutate({ ...data, ...form })}>{t("common.do.save")}</Button></div>
      </div>
    </Panel>
  );
}
