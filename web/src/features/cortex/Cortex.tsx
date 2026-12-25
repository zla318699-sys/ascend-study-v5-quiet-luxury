import { useQuery } from "@tanstack/react-query";
import { History, SlidersHorizontal } from "lucide-react";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import { useAdvice } from "@/api/advice";
import { api, ok, type Schemas } from "@/api/client";
import { cortexQuery } from "@/api/queries";
import { useAction } from "@/api/query";
import { advicePath } from "@/app/paths";
import { Orb } from "@/app/nova/Orb";
import { Button, ButtonLink } from "@/ds/button";
import { Rows } from "@/ds/chart";
import { Chip, Empty, Loaded, Page, Panel, Skeleton } from "@/ds/layout";
import { Reasons } from "@/ds/reasons";
import { useFormat } from "@/i18n/format";

type Advice = Schemas["Recommendation"];
type View = Schemas["CortexView"];

export function Component() {
  const { t } = useTranslation();
  const query = useQuery(cortexQuery);
  return (
    <Page
      title={t("cortex.title")} lead={t("cortex.lead")}
      actions={<><ButtonLink icon={History} to="/cortex/decisions">{t("cortex.log")}</ButtonLink><ButtonLink icon={SlidersHorizontal} to="/cortex/strategy">{t("cortex.strategy")}</ButtonLink></>}
    >
      <Loaded query={query} skeleton={<Skeleton className="h-[34rem]" />}>
        {(data) => (
          <div className="grid gap-6 xl:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
            <Suggestions items={data.recommendations} />
            <div className="grid content-start gap-6">
              <TrendPanel trend={data.trend} />
              <Confidence data={data.calibration} />
              <Hours bands={data.hours} />
              <Kinds counts={data.mistakes_by_kind} />
            </div>
            <Withheld items={data.withheld} />
          </div>
        )}
      </Loaded>
    </Page>
  );
}

function Suggestions({ items }: { items: Advice[] }) {
  const { t } = useTranslation();
  const say = useAdvice();
  const format = useFormat();
  const navigate = useNavigate();
  const decide = useAction(({ item, decision }: { item: Advice; decision: "accepted" | "dismissed" | "snoozed" }) => ok(api.POST("/api/v1/cortex/decisions", { body: { code: item.code, engine: item.engine, decision } })), {
    done: (_, { decision }) => (decision === "accepted" ? null : t(`cortex.${decision}`)),
    then: (_, { item, decision }) => { if (decision === "accepted") void navigate(advicePath(item.kind, item.target)); },
  });
  return (
    <section>
      <h2 className="mb-4 flex items-center gap-3 text-xl"><Orb state="explaining" className="h-11 w-10" />{t("cortex.now")}</h2>
      {items.length ? (
        <ol className="grid gap-4">
          {items.map((item, index) => (
            <Panel as="li" key={item.code} className={index ? "" : "border-accent"}>
              <div className="flex flex-wrap items-center gap-2">
                <Chip tone="accent">{t("cortex.by", { engine: t(`reasons.engine.${item.engine}`) })}</Chip>
                {item.minutes ? <span className="text-sm text-muted">{format.duration(item.minutes)}</span> : null}
              </div>
              <p className="mt-2.5 text-lg leading-snug font-semibold">{say(item)}</p>
              <Reasons open className="mt-2" reasons={item.reasons} note={`${t("reasons.evidence", { count: item.evidence_count })}، ${t("reasons.sure", { level: t(`common.level.${item.confidence}`) })}`} />
              <div className="mt-4 flex flex-wrap gap-2">
                <Button tone={index ? "quiet" : "primary"} disabled={decide.isPending} onClick={() => decide.mutate({ item, decision: "accepted" })}>{t("common.do.start")}</Button>
                <Button tone="plain" disabled={decide.isPending} onClick={() => decide.mutate({ item, decision: "snoozed" })}>{t("cortex.later")}</Button>
                <Button tone="plain" disabled={decide.isPending} onClick={() => decide.mutate({ item, decision: "dismissed" })}>{t("cortex.dismiss")}</Button>
              </div>
            </Panel>
          ))}
        </ol>
      ) : <Empty title={t("cortex.none")} body={t("cortex.noneBody")} action={<ButtonLink tone="primary" to="/practice">{t("practice.title")}</ButtonLink>} />}
    </section>
  );
}

function Pair({ rows }: { rows: [string, string][] }) {
  return (
    <dl className="mt-3 grid gap-1.5 text-sm">
      {rows.map(([name, value]) => <div key={name} className="flex justify-between gap-4 border-t border-line pt-1.5"><dt className="text-muted">{name}</dt><dd className="num font-semibold">{value}</dd></div>)}
    </dl>
  );
}

function TrendPanel({ trend }: { trend: View["trend"] }) {
  const { t } = useTranslation();
  const format = useFormat();
  const { recent, previous } = trend;
  const change = recent !== null && previous !== null ? recent - previous : null;
  const share = (value: number | null) => (value === null ? "" : format.share(value));
  let text: ReactNode = t("cortex.trendFew");
  if (change !== null) text = t(change > 0.04 ? "cortex.trendUp" : change < -0.04 ? "cortex.trendDown" : "cortex.trendFlat", { recent: share(recent), previous: share(previous) });
  return (
    <Panel title={t("cortex.trend")}>
      <p>{text}</p>
      {change === null ? null : (
        <div className="mt-4"><Rows title={t("cortex.trend")} unit="" max={1} bars={[{ key: "recent", label: t("cortex.recent"), value: recent ?? 0, shown: share(recent) }, { key: "previous", label: t("cortex.previous"), value: previous ?? 0, shown: share(previous) }]} /></div>
      )}
    </Panel>
  );
}

function Confidence({ data }: { data: View["calibration"] }) {
  const { t } = useTranslation();
  const format = useFormat();
  const rows = ([["sure", data.sure_and_right], ["unsure", data.unsure_but_right]] as const).flatMap(([key, value]): [string, string][] => (value === null ? [] : [[t(`cortex.${key}`), format.share(value)]]));
  return (
    <Panel title={t("cortex.calibration")}>
      <p>{t(`cortex.verdict.${data.verdict}`)}</p>
      {rows.length ? <Pair rows={rows} /> : null}
    </Panel>
  );
}

function Hours({ bands }: { bands: View["hours"] }) {
  const { t } = useTranslation();
  const format = useFormat();
  return (
    <Panel title={t("cortex.hours")}>
      {bands.length ? (
        <>
          <p className="mb-4 text-sm text-muted">{t("cortex.hoursBody")}</p>
          <Rows title={t("cortex.hours")} unit="" max={1} bars={bands.map((band) => ({ key: band.band, label: t(`cortex.band.${band.band}`), value: band.accuracy, shown: format.share(band.accuracy), detail: t("common.unit.questions", { count: band.answered }) }))} />
        </>
      ) : <p className="text-muted">{t("cortex.noHours")}</p>}
    </Panel>
  );
}

function Kinds({ counts }: { counts: View["mistakes_by_kind"] }) {
  const { t } = useTranslation();
  const format = useFormat();
  const rows = Object.entries(counts).sort((a, b) => b[1] - a[1]);
  return (
    <Panel title={t("cortex.mistakes")} action={<ButtonLink tone="plain" size="sm" to="/mistakes">{t("mistake.page")}</ButtonLink>}>
      {rows.length ? <Rows title={t("cortex.mistakes")} unit="" bars={rows.map(([kind, count]) => ({ key: kind, label: t(`mistake.kind.${kind as "forgetting"}`), value: count, shown: format.number(count) }))} /> : <p className="text-muted">{t("cortex.noMistakes")}</p>}
    </Panel>
  );
}

/** A quiet engine still explains itself: what was considered, and why it was not said. */
function Withheld({ items }: { items: View["withheld"] }) {
  const { t } = useTranslation();
  if (!items.length) return null;
  const groups = new Map(items.map((item) => [`${item.engine}/${item.why}`, item]));
  return (
    <details className="xl:col-span-2">
      <summary className="tap inline-flex cursor-pointer items-center font-semibold text-action-ink">{t("cortex.withheld")}</summary>
      <p className="text-sm text-muted">{t("cortex.withheldBody")}</p>
      <ul className="mt-3 grid gap-x-10 gap-y-2 text-sm md:grid-cols-2">
        {[...groups].map(([key, item]) => <li key={key} className="border-t border-line pt-2"><span className="font-semibold">{t(`reasons.engine.${item.engine}`)}: </span>{t(`reasons.withheld.${item.why}`)}</li>)}
      </ul>
    </details>
  );
}
