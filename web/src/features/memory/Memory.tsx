import { useQuery } from "@tanstack/react-query";
import { CircleAlert, Clock, Castle, ListTree, ShieldCheck, type LucideIcon } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router";
import type { Schemas } from "@/api/client";
import { memoryQuery, universeQuery } from "@/api/queries";
import { ButtonLink, Go } from "@/ds/button";
import { Bars } from "@/ds/chart";
import { cx } from "@/ds/cx";
import { Empty, Loaded, Page, Panel, Skeleton } from "@/ds/layout";
import { Ring } from "@/ds/mastery";
import { Tabs } from "@/ds/tabs";
import { Niche } from "@/features/home/Arcade";
import { useFormat, useTitle } from "@/i18n/format";

type Item = Schemas["ReviewItemView"];
type Risk = Item["risk"];
const TABS = ["reviews", "maps", "palace"] as const;
const RISK: Record<Risk, { icon: LucideIcon; tone: string }> = {
  high: { icon: CircleAlert, tone: "text-bad" },
  medium: { icon: Clock, tone: "text-warn" },
  low: { icon: ShieldCheck, tone: "text-good" },
};

export function Component() {
  const { t } = useTranslation();
  const [params, setParams] = useSearchParams();
  const tab = TABS.find((item) => item === params.get("tab")) ?? "reviews";
  return (
    <Page title={t("memory.title")} lead={t("memory.lead")}>
      <Tabs label={t("memory.title")} value={tab} onChange={(key) => setParams(key === "reviews" ? {} : { tab: key }, { replace: true })} tabs={TABS.map((key) => ({ key, label: t(`memory.tab.${key}`) }))}>
        {tab === "reviews" ? <Reviews /> : tab === "maps" ? <Maps /> : <Palace />}
      </Tabs>
    </Page>
  );
}

function Reviews() {
  const { t } = useTranslation();
  const format = useFormat();
  const query = useQuery(memoryQuery);
  return (
    <Loaded query={query} skeleton={<Skeleton className="h-96" />}>
      {(data) => data.items.length ? (
        <div className="grid gap-6 lg:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)]">
          <Panel tone="chrome" className="relative flex flex-col justify-center overflow-hidden p-7 sm:p-10">
            <div aria-hidden className="tiled pointer-events-none absolute inset-0 opacity-[0.05]" />
            <div className="relative">
              <h2 className="text-2xl font-light sm:text-3xl">{t("memory.due", { count: data.due.length })}</h2>
              <p className="mt-2 text-chrome-muted">{data.due.length ? t("memory.dueBody", { duration: format.duration(data.due.length * 3) }) : t("memory.restBody")}</p>
              {data.due.length
                ? <ButtonLink to="/memory/review" tone="lit" size="lg" className="mt-6">{t("memory.start")}</ButtonLink>
                : <ButtonLink to="/practice" tone="lit" size="lg" className="mt-6">{t("practice.title")}</ButtonLink>}
            </div>
          </Panel>
          <Panel className="flex items-center gap-6">
            <Ring size={112} stroke={10} share={data.retention ?? 0} label={`${t("memory.retention")}: ${data.retention === null ? t("common.none") : format.share(data.retention)}`}>
              <span className="num text-2xl font-light">{data.retention === null ? "" : format.share(data.retention)}</span>
            </Ring>
            <div>
              <h2 className="text-lg">{t("memory.retention")}</h2>
              <p className="text-sm text-muted">{t("memory.retentionBody", { count: data.reviews_done })}</p>
            </div>
          </Panel>
          <Panel title={t("memory.load")} className="lg:col-span-2">
            <Bars
              title={t("memory.load")} unit={t("memory.loadUnit")} every={5} height={120}
              bars={data.upcoming.map((day, index) => ({
                key: day.on, value: day.count, shown: format.number(day.count), name: format.day(day.on),
                label: index ? format.date(day.on, { day: "numeric", month: "short" }) : t("common.when.today"), strong: index === 0,
              }))}
            />
          </Panel>
          <section className="lg:col-span-2">
            <h2 className="mb-1 text-xl">{t("memory.all")}</h2>
            <ul className="grid gap-x-10 md:grid-cols-2">
              {data.items.map((item) => <Row key={item.id} item={item} steps={data.intervals.length} />)}
            </ul>
          </section>
        </div>
      ) : <Empty title={t("memory.empty")} body={t("memory.emptyBody")} action={<ButtonLink tone="primary" to="/study">{t("study.title")}</ButtonLink>} />}
    </Loaded>
  );
}

function Row({ item, steps }: { item: Item; steps: number }) {
  const { t } = useTranslation();
  const title = useTitle();
  const format = useFormat();
  const look = RISK[item.risk];
  const days = t("common.unit.days", { count: item.interval_days });
  return (
    <li className="border-b border-line">
      <Go to={`/memory/history/${item.concept.id}`} className="flex items-center gap-4 rounded-xs py-3.5 text-text no-underline hover:text-action-ink">
        <look.icon aria-hidden className={cx("size-6", look.tone)} strokeWidth={1.6} />
        <span className="min-w-0 flex-1">
          <span className="block leading-snug font-semibold">{title(item.concept.title)}</span>
          <span className="text-sm text-muted">{t(`memory.risk.${item.risk}`)}، {item.days_overdue > 0 ? t("memory.late", { days: t("common.unit.days", { count: item.days_overdue }) }) : format.relative(item.due_on)}</span>
        </span>
        <span role="img" aria-label={t("memory.ladder", { step: item.step + 1, total: steps, days })} title={t("memory.ladder", { step: item.step + 1, total: steps, days })} className="flex items-end gap-1">
          {Array.from({ length: steps }, (_, index) => <span key={index} className={cx("w-1.5 rounded-t-full", index <= item.step ? "bg-accent" : "bg-line")} style={{ blockSize: 8 + index * 3.5 }} />)}
        </span>
      </Go>
    </li>
  );
}

function Maps() {
  const { t } = useTranslation();
  const title = useTitle();
  const query = useQuery(universeQuery);
  return (
    <>
      <p className="mb-6 max-w-2xl text-muted">{t("memory.mapsLead")}</p>
      <Loaded query={query}>
        {({ subjects }) => (
          <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {subjects.map((subject) => (
              <li key={subject.subject_id}>
                <Go to={`/memory/mindmap/${subject.subject_id}`} className="paper group flex items-center gap-5 overflow-hidden rounded-card pe-5 text-text no-underline hover:shadow-lift">
                  <span className="relative h-32 w-24 shrink-0 overflow-hidden"><Niche code={subject.code} stage={subject.stage} className="absolute inset-0 size-full object-cover object-[50%_46%] transition-transform duration-(--slow) group-hover:scale-105" /></span>
                  <span>
                    <span className="block text-lg leading-snug font-semibold">{title(subject.title)}</span>
                    <span className="mt-1 flex items-center gap-2 text-sm text-action-ink"><ListTree aria-hidden className="size-4" />{t("memory.openMap")}</span>
                  </span>
                </Go>
              </li>
            ))}
          </ul>
        )}
      </Loaded>
    </>
  );
}

function Palace() {
  const { t } = useTranslation();
  return <Empty title={t("palace.title")} body={t("memory.palaceLead")} action={<ButtonLink tone="primary" icon={Castle} to="/memory/palace">{t("memory.openPalace")}</ButtonLink>} />;
}
