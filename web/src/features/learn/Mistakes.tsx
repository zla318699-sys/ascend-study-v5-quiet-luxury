import { useQuery } from "@tanstack/react-query";
import { ChevronDown } from "lucide-react";
import { useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router";
import type { Schemas } from "@/api/client";
import { mistakesQuery } from "@/api/queries";
import { ButtonLink } from "@/ds/button";
import { Rows } from "@/ds/chart";
import { Check } from "@/ds/field";
import { Chip, Empty, Loaded, Page, Panel, Skeleton } from "@/ds/layout";
import { Mixed, Prose } from "@/ds/mixed";
import { SubjectSelect } from "@/features/shared/pick";
import { useFormat, useTitle } from "@/i18n/format";
import { MistakeDna } from "./question/MistakeDna";

type Mistake = Schemas["MistakeView"];
type Kind = NonNullable<Mistake["confirmed_kind"]>;
const TONE = { suspected: "warn", confirmed: "accent", resolved: "good" } as const;

export function Component() {
  const { t } = useTranslation();
  const format = useFormat();
  const [params, setParams] = useSearchParams();
  const subject = params.get("subject") ?? "";
  const resolved = params.get("resolved") === "1";
  const open = params.get("open");
  const query = useQuery(mistakesQuery({ ...(subject && { subject_id: subject }), ...(resolved && { include_resolved: true }) }));
  const set = (patch: Record<string, string>) => {
    const next = { ...Object.fromEntries(params), ...patch };
    setParams(Object.fromEntries(Object.entries(next).filter(([key, value]) => value && key !== "open")), { replace: true });
  };
  return (
    <Page title={t("mistake.page")} lead={t("mistake.lead")} actions={<ButtonLink tone="primary" to="/practice">{t("practice.title")}</ButtonLink>}>
      <div className="mb-6 flex flex-wrap items-end gap-x-8 gap-y-3">
        <SubjectSelect className="w-full sm:w-72" label={t("mistake.subject")} all={t("mistake.allSubjects")} value={subject} onChange={(id) => set({ subject: id })} />
        <Check checked={resolved} onChange={(event) => set({ resolved: event.target.checked ? "1" : "" })}>{t("mistake.showResolved")}</Check>
      </div>
      <Loaded query={query} skeleton={<Skeleton className="h-96" />}>
        {(data) => {
          const kinds = Object.entries(data.by_kind).sort((a, b) => b[1] - a[1]) as [Kind, number][];
          return data.items.length ? (
            <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
              <div>
                <p role="status" className="mb-3 text-sm text-muted">{t("mistake.open", { count: data.open_count })}</p>
                <ul className="grid gap-3">{data.items.map((item) => <Entry key={item.id} mistake={item} start={item.id === open} />)}</ul>
              </div>
              {kinds.length ? (
                <aside>
                  <Panel title={t("mistake.byKind")}>
                    <Rows title={t("mistake.byKind")} unit="" bars={kinds.map(([kind, count]) => ({ key: kind, label: t(`mistake.kind.${kind}`), value: count, shown: format.number(count) }))} />
                  </Panel>
                </aside>
              ) : null}
            </div>
          ) : <Empty title={t("mistake.empty")} body={t("mistake.emptyBody")} action={<ButtonLink to="/practice">{t("practice.title")}</ButtonLink>} />;
        }}
      </Loaded>
    </Page>
  );
}

function Entry({ mistake, start }: { mistake: Mistake; start: boolean }) {
  const { t } = useTranslation();
  const title = useTitle();
  const format = useFormat();
  const box = useRef<HTMLDetailsElement>(null);
  useEffect(() => {
    if (start) box.current?.scrollIntoView({ block: "center" });
  }, [start]);
  return (
    <li>
      <details ref={box} open={start} className="paper group rounded-card">
        <summary className="flex cursor-pointer list-none items-center gap-4 rounded-card p-5 [&::-webkit-details-marker]:hidden">
          <span className="min-w-0 flex-1">
            <span className="flex flex-wrap items-center gap-2">
              <Chip tone={TONE[mistake.status]}>{t(`mistake.${mistake.status}`)}</Chip>
              <span className="text-sm text-muted">{title(mistake.concept_title)}، {t("mistake.occurrences", { times: t("common.unit.times", { count: mistake.occurrences }) })}، {format.relative(mistake.updated_at)}</span>
            </span>
            <span dir="auto" className="mt-1.5 line-clamp-2 font-semibold"><Mixed>{mistake.question.prompt}</Mixed></span>
          </span>
          <ChevronDown aria-hidden className="size-5 shrink-0 text-muted transition-transform duration-(--normal) group-open:rotate-180" />
        </summary>
        <div className="grid gap-6 border-t border-line p-5 sm:p-6">
          <Prose text={mistake.question.prompt} />
          {mistake.status === "resolved" ? <p className="text-good">{t("mistake.resolved")}</p> : <MistakeDna mistake={mistake} />}
          {mistake.status !== "resolved" ? (
            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
              <p className="num text-sm text-muted">{t("mistake.progress", { done: mistake.correct_since })}</p>
              <ButtonLink size="sm" to={`/practice?subject=${mistake.subject_id}&concept=${mistake.concept_id}`}>{t("mistake.remedy.retest")}</ButtonLink>
            </div>
          ) : null}
        </div>
      </details>
    </li>
  );
}
