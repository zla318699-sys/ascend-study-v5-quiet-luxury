import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";
import { conceptQuery } from "@/api/queries";
import { ButtonLink, Go } from "@/ds/button";
import { Bars } from "@/ds/chart";
import { cx } from "@/ds/cx";
import { Empty, Loaded, Page, Panel } from "@/ds/layout";
import { Reasons } from "@/ds/reasons";
import { useFormat, useTitle } from "@/i18n/format";
import { scheduleQuery } from "./data";

const TONE = { again: "border-bad", hard: "border-warn", good: "border-good", easy: "border-accent" } as const;

export function Component() {
  const { t } = useTranslation();
  const title = useTitle();
  const format = useFormat();
  const { conceptId = "" } = useParams();
  const concept = useQuery(conceptQuery(conceptId));
  const query = useQuery(scheduleQuery(conceptId));
  const name = title(concept.data?.title);
  return (
    <Page
      title={t("memory.history")} lead={name ? t("memory.historyLead", { title: name }) : undefined}
      eyebrow={<Go to="/memory" className="tap inline-flex items-center text-action-ink">{t("memory.title")}</Go>}
      actions={<ButtonLink to={`/concepts/${conceptId}`}>{t("universe.open")}</ButtonLink>}
    >
      <Loaded query={query}>
        {({ item, log }) => log.length ? (
          <div className="grid gap-6 lg:grid-cols-2">
            <ol className="grid content-start gap-5">
              {log.map((entry) => (
                <li key={entry.at} className={cx("border-s-3 ps-4", TONE[entry.rating])}>
                  <p className="font-semibold">{format.day(entry.at)}</p>
                  <p>{t("memory.rated", { rating: t(`common.rating.${entry.rating}`), days: t("common.unit.days", { count: entry.interval_days }) })}</p>
                  <Reasons reasons={entry.reasons} open className="mt-0.5" />
                </li>
              ))}
            </ol>
            <div className="grid content-start gap-6">
              {item ? <Panel><p className="text-lg">{t(item.days_overdue > 0 ? "session.schedule.late" : "session.schedule.next", { when: format.relative(item.due_on) })}</p><p className="text-sm text-muted">{format.day(item.due_on)}</p></Panel> : null}
              <Panel title={t("memory.intervals")}>
                <Bars
                  title={t("memory.intervals")} unit={t("memory.days")}
                  bars={[...log].reverse().map((entry) => ({ key: entry.at, value: entry.interval_days, shown: format.number(entry.interval_days), label: format.date(entry.at, { day: "numeric", month: "numeric" }), name: format.day(entry.at), detail: t(`common.rating.${entry.rating}`) }))}
                />
              </Panel>
            </div>
          </div>
        ) : <Empty title={t("memory.noHistory")} body={item ? t("session.schedule.next", { when: format.relative(item.due_on) }) : undefined} action={<ButtonLink to={`/concepts/${conceptId}`}>{t("universe.open")}</ButtonLink>} />}
      </Loaded>
    </Page>
  );
}
