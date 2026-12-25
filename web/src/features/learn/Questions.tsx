import { useInfiniteQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router";
import { api, ok, type Schemas } from "@/api/client";
import { Button } from "@/ds/button";
import { Dialog } from "@/ds/dialog";
import { Field, Select } from "@/ds/field";
import { Chip, DemoTag, Empty, ErrorState, Page, Skeleton } from "@/ds/layout";
import { Mixed } from "@/ds/mixed";
import { ConceptSelect, SubjectSelect } from "@/features/shared/pick";
import { useTitle } from "@/i18n/format";
import type { Question } from "./question/AnswerInput";
import { Try } from "./question/Try";

type Kind = NonNullable<Schemas["QuestionView"]["payload"]["kind"]>;
const KINDS: readonly Kind[] = ["mcq", "true_false", "cloze", "ordering", "matching", "short", "simulation", "code_trace", "sql"];

export function Component() {
  const { t } = useTranslation();
  const title = useTitle();
  const [params, setParams] = useSearchParams();
  const filter = { subject: params.get("subject") ?? "", concept: params.get("concept") ?? "", kind: params.get("kind") ?? "" };
  const [open, setOpen] = useState<Question | null>(null);
  const kind = KINDS.find((item) => item === filter.kind);
  const query = useInfiniteQuery({
    queryKey: ["questions", filter],
    initialPageParam: 0,
    queryFn: ({ signal, pageParam }) =>
      ok(api.GET("/api/v1/questions", {
        signal,
        params: { query: { offset: pageParam, limit: 20, ...(filter.subject && { subject_id: filter.subject }), ...(filter.concept && { concept_id: filter.concept }), ...(kind && { kind }) } },
      })),
    getNextPageParam: (page) => page.next_offset,
  });
  const set = (patch: Partial<typeof filter>) => setParams(Object.fromEntries(Object.entries({ ...filter, ...patch }).filter(([, value]) => value)), { replace: true });
  const items = query.data?.pages.flatMap((page) => page.items) ?? [];
  const total = query.data?.pages[0]?.total ?? 0;
  return (
    <Page title={t("bank.title")} lead={t("bank.lead")}>
      <div className="mb-6 grid gap-4 sm:grid-cols-3">
        <SubjectSelect label={t("study.subject")} all={t("practice.all")} value={filter.subject} onChange={(subject) => set({ subject, concept: "" })} />
        <ConceptSelect label={t("bank.concept")} all={t("bank.allConcepts")} subject={filter.subject} value={filter.concept} onChange={(concept) => set({ concept })} />
        <Field label={t("bank.kind")}>
          <Select value={filter.kind} onChange={(event) => set({ kind: event.target.value })}>
            <option value="">{t("bank.allKinds")}</option>
            {KINDS.map((item) => <option key={item} value={item}>{t(`question.kind.${item}`)}</option>)}
          </Select>
        </Field>
      </div>
      {query.isPending ? <Skeleton className="h-96" /> : query.isError ? <ErrorState error={query.error} onRetry={() => void query.refetch()} /> : items.length ? (
        <>
          <p role="status" className="num mb-2 text-sm text-muted">{t("common.unit.questions", { count: total })}</p>
          <ul className="grid gap-x-8 lg:grid-cols-2">
            {items.map((item) => (
              <li key={item.id} className="flex items-start justify-between gap-4 border-b border-line py-4">
                <div className="min-w-0">
                  <p dir="auto" className="line-clamp-3 font-semibold"><Mixed>{item.prompt}</Mixed></p>
                  <p className="mt-1.5 flex flex-wrap items-center gap-2 text-sm text-muted">
                    {title(item.concept_title)} <Chip>{t(`question.kind.${item.payload.kind ?? "mcq"}`)}</Chip><DemoTag show={item.synthetic} />
                  </p>
                </div>
                <Button size="sm" onClick={() => setOpen(item)}>{t("bank.try")}</Button>
              </li>
            ))}
          </ul>
          {query.hasNextPage ? <div className="mt-6 text-center"><Button busy={query.isFetchingNextPage} onClick={() => void query.fetchNextPage()}>{t("bank.more")}</Button></div> : null}
        </>
      ) : <Empty title={t("bank.empty")} body={t("bank.emptyBody")} />}
      <Dialog open={Boolean(open)} onClose={() => setOpen(null)} wide title={open ? title(open.concept_title) : ""}>
        {open ? <div className="pb-4"><Try key={open.id} question={open} after={<Button tone="primary" onClick={() => setOpen(null)}>{t("bank.close")}</Button>} /></div> : null}
      </Dialog>
    </Page>
  );
}
