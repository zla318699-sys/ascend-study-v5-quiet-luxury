import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router";
import { api, ok } from "@/api/client";
import { subjectsQuery } from "@/api/queries";
import { Go } from "@/ds/button";
import { DemoTag, Empty, Loaded, Page } from "@/ds/layout";
import { SubjectSelect } from "@/features/shared/pick";
import { useTitle } from "@/i18n/format";
import { SearchBar } from "./Library";

export function Component() {
  const { t } = useTranslation();
  const title = useTitle();
  const [params, setParams] = useSearchParams();
  const q = params.get("q") ?? "";
  const subject = params.get("subject") ?? "";
  const subjects = useQuery(subjectsQuery);
  const query = useQuery({
    queryKey: ["library-search", q, subject],
    queryFn: ({ signal }) => ok(api.GET("/api/v1/library/search", { signal, params: { query: { q, ...(subject && { subject_id: subject }) } } })),
    enabled: q.length >= 2,
  });
  return (
    <Page
      title={t("library.search")} width="text"
      eyebrow={<Go to="/library" className="tap inline-flex items-center text-action-ink">{t("library.title")}</Go>}
    >
      <SearchBar key={`${q}${subject}`} start={q} subject={subject} />
      <SubjectSelect className="mt-5 max-w-72" label={t("library.subject")} all={t("library.all")} value={subject} onChange={(id) => setParams({ q, ...(id && { subject: id }) }, { replace: true })} />
      <div className="mt-7">
        {q.length < 2 ? <p className="text-muted">{t("library.start")}</p> : (
          <Loaded query={query}>
            {({ items }) => items.length ? (
              <>
                <p role="status" className="mb-2 text-sm text-muted">{items.length === 20 ? t("library.first") : t("library.results", { count: items.length })}</p>
                <ol className="divide-y divide-line">
                  {items.map((hit) => (
                    <li key={`${hit.document_id}-${hit.page_number}`} className="py-4">
                      <Go to={`/library/${hit.document_id}?page=${hit.page_number}`} className="block rounded-xs text-text no-underline hover:text-action-ink">
                        <span className="block font-semibold"><bdi>{hit.section ?? hit.document_title}</bdi></span>
                        <span dir="auto" className="mt-0.5 block text-muted">
                          {hit.snippet.map((part, index) => (index % 2 ? <mark key={index} className="rounded-xs bg-accent-soft px-0.5 font-semibold text-accent-ink">{part}</mark> : part))}
                        </span>
                        <span className="mt-1 block text-sm text-muted">
                          <bdi>{hit.document_title}</bdi>، {t("common.source.page", { page: hit.page_number })}، {title(subjects.data?.items.find((item) => item.id === hit.subject_id)?.title)}
                        </span>
                      </Go>
                      <span className="mt-1.5 block"><DemoTag show={hit.synthetic} /></span>
                    </li>
                  ))}
                </ol>
              </>
            ) : <Empty title={t("library.nothing", { q })} body={t("library.nothingBody")} />}
          </Loaded>
        )}
      </div>
    </Page>
  );
}
