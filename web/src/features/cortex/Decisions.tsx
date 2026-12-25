import { useInfiniteQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { useAdvice } from "@/api/advice";
import { api, ok } from "@/api/client";
import { Button, ButtonLink, Go } from "@/ds/button";
import { Chip, Empty, ErrorState, Page, Skeleton } from "@/ds/layout";
import { Reasons } from "@/ds/reasons";
import { useFormat } from "@/i18n/format";

const TONE = { accepted: "good", dismissed: "plain", snoozed: "accent" } as const;

export function Component() {
  const { t } = useTranslation();
  const say = useAdvice();
  const format = useFormat();
  const query = useInfiniteQuery({
    queryKey: ["cortex", "decisions"],
    initialPageParam: null as string | null,
    queryFn: ({ signal, pageParam }) => ok(api.GET("/api/v1/cortex/decisions", { signal, params: { query: { limit: 20, ...(pageParam && { cursor: pageParam }) } } })),
    getNextPageParam: (page) => page.next_cursor,
  });
  const items = query.data?.pages.flatMap((page) => page.items) ?? [];
  return (
    <Page title={t("decisions.title")} lead={t("decisions.lead")} width="text" eyebrow={<Go to="/cortex" className="tap inline-flex items-center text-action-ink">{t("cortex.title")}</Go>}>
      {query.isPending ? <Skeleton className="h-80" /> : query.isError ? <ErrorState error={query.error} onRetry={() => void query.refetch()} /> : items.length ? (
        <>
          <ol className="divide-y divide-line">
            {items.map((item) => (
              <li key={item.id} className="py-5 first:pt-0">
                <div className="flex flex-wrap items-center gap-2 text-sm text-muted">
                  <Chip tone={TONE[item.decision]}>{t(`decisions.${item.decision}`)}</Chip>
                  <time dateTime={item.at}>{format.day(item.at)}، {format.time(item.at)}</time>
                  <span>{t("cortex.by", { engine: t(`reasons.engine.${item.advice.engine}`) })}</span>
                </div>
                <p className="mt-1.5 font-semibold">{say(item.advice)}</p>
                <Reasons reasons={item.advice.reasons} />
                {item.quiet_until ? <p className="text-sm text-muted">{t("decisions.until", { day: format.day(item.quiet_until) })}</p> : null}
                {item.note ? <p dir="auto" className="mt-1 border-s-3 border-accent ps-3 text-sm">{item.note}</p> : null}
              </li>
            ))}
          </ol>
          {query.hasNextPage ? <div className="mt-6 text-center"><Button busy={query.isFetchingNextPage} onClick={() => void query.fetchNextPage()}>{t("decisions.more")}</Button></div> : null}
        </>
      ) : <Empty title={t("decisions.empty")} body={t("decisions.emptyBody")} action={<ButtonLink to="/cortex">{t("cortex.title")}</ButtonLink>} />}
    </Page>
  );
}
