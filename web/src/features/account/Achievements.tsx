import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import type { Schemas } from "@/api/client";
import { achievementsQuery } from "@/api/queries";
import { ButtonLink } from "@/ds/button";
import { Empty, Loaded, Page, Skeleton } from "@/ds/layout";
import { Seal, useAchievementTitle } from "@/ds/seal";
import { useFormat } from "@/i18n/format";

const KINDS = ["summit", "collection", "crystal", "record", "badge", "milestone"] as const satisfies readonly Schemas["AchievementView"]["kind"][];

export function Component() {
  const { t } = useTranslation();
  const name = useAchievementTitle();
  const format = useFormat();
  const query = useQuery(achievementsQuery);
  return (
    <Page title={t("achievements.title")} lead={t("achievements.lead")}>
      <Loaded query={query} skeleton={<Skeleton className="h-80" />}>
        {({ items }) => items.length ? (
          <div className="grid gap-10">
            {KINDS.map((kind) => {
              const some = items.filter((item) => item.kind === kind);
              return some.length ? (
                <section key={kind}>
                  <h2 className="mb-4 flex items-baseline gap-3 text-xl">{t(`achievements.kind.${kind}`)}<span className="text-sm font-normal text-muted">{t("achievements.count", { count: some.length })}</span></h2>
                  <ul className="grid gap-x-8 gap-y-6 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
                    {some.map((item) => (
                      <li key={item.id} className="flex items-center gap-4">
                        <Seal kind={item.kind} className="size-20" />
                        <div><p className="leading-snug font-semibold">{name(item)}</p><p className="text-sm text-muted">{t("achievements.earned", { day: format.date(item.earned_at) })}</p></div>
                      </li>
                    ))}
                  </ul>
                </section>
              ) : null;
            })}
          </div>
        ) : <Empty title={t("achievements.empty")} body={t("achievements.emptyBody")} action={<ButtonLink tone="primary" to="/study">{t("study.title")}</ButtonLink>} />}
      </Loaded>
    </Page>
  );
}
