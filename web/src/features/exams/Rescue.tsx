import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { MoonStar } from "lucide-react";
import { useDeferredValue, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useParams } from "react-router";
import { api, ok } from "@/api/client";
import { studyPath } from "@/app/paths";
import { ButtonLink, Go } from "@/ds/button";
import { RangeInput } from "@/ds/field";
import { Empty, Loaded, Page, Panel, Skeleton } from "@/ds/layout";
import { Ring } from "@/ds/mastery";
import { Reasons } from "@/ds/reasons";
import { SubjectSelect } from "@/features/shared/pick";
import { useFormat, useTitle } from "@/i18n/format";

export function Component() {
  const { t } = useTranslation();
  const title = useTitle();
  const format = useFormat();
  const navigate = useNavigate();
  const { subjectId = "" } = useParams();
  const [minutes, setMinutes] = useState(120);
  const asked = useDeferredValue(minutes);
  const query = useQuery({
    queryKey: ["rescue", subjectId, asked],
    queryFn: ({ signal }) => ok(api.GET("/api/v1/cortex/rescue", { signal, params: { query: { subject_id: subjectId, minutes: asked } } })),
    enabled: Boolean(subjectId),
    placeholderData: keepPreviousData,
  });
  return (
    <Page title={t("rescue.title")} lead={t("rescue.lead")} eyebrow={<Go to="/exams" className="tap inline-flex items-center text-action-ink">{t("exams.title")}</Go>}>
      <div className="grid gap-7 lg:grid-cols-[20rem_minmax(0,1fr)]">
        <Panel className="self-start">
          <div className="grid gap-6">
            <SubjectSelect label={t("rescue.subject")} value={subjectId} onChange={(id) => void navigate(`/exams/rescue/${id}`, { replace: true })} />
            <RangeInput label={t("rescue.time")} min={20} max={720} step={10} value={minutes} onChange={setMinutes} show={format.duration(minutes)} />
            {query.data ? (
              <div className="flex items-center gap-5 border-t border-line pt-5">
                <Ring size={84} share={query.data.covered} label={format.share(query.data.covered)}><span className="num font-semibold">{format.share(query.data.covered)}</span></Ring>
                <div className="text-sm"><p>{t("rescue.covered", { percent: format.share(query.data.covered) })}</p><p className="text-muted">{t("rescue.uses", { duration: format.duration(query.data.minutes) })}</p></div>
              </div>
            ) : null}
            <p className="flex gap-3 border-t border-line pt-5 text-sm text-muted"><MoonStar aria-hidden className="size-5 shrink-0 text-accent-ink" strokeWidth={1.6} />{t("rescue.sleep")}</p>
          </div>
        </Panel>
        {subjectId ? (
          <Loaded query={query} skeleton={<Skeleton className="h-96" />}>
            {(data) => data.items.length ? (
              <div>
                <h2 className="mb-3 text-xl">{t("rescue.plan")}</h2>
                <ol className="grid gap-3">
                  {data.items.map((item, index) => (
                    <li key={item.concept_id} className="paper flex flex-wrap items-center gap-x-5 gap-y-3 rounded-card p-5">
                      <span aria-hidden className="num grid h-12 w-10 place-items-center rounded-t-full rounded-b-xs border-2 border-accent pt-1.5 font-semibold">{format.number(index + 1)}</span>
                      <div className="min-w-0 flex-1 basis-52">
                        <p className="leading-snug font-semibold">{title(item.title)}</p>
                        <p className="num text-sm text-muted">{format.duration(item.minutes)}، {t("rescue.gain", { percent: format.share(item.gain) })}</p>
                        <Reasons reasons={item.reasons} open className="mt-1" />
                      </div>
                      <ButtonLink size="sm" to={studyPath(item.concept_id, { mode: "revision" })}>{t("rescue.start")}</ButtonLink>
                    </li>
                  ))}
                </ol>
                {data.left_out.length ? (
                  <section className="mt-7">
                    <h2 className="text-lg">{t("rescue.left")}</h2>
                    <p className="text-sm text-muted">{t("rescue.leftBody")}</p>
                    <p className="mt-2">{data.left_out.map(title).join("، ")}</p>
                  </section>
                ) : null}
              </div>
            ) : <Empty title={t("rescue.none")} body={t("rescue.noneBody")} action={<ButtonLink to={`/exams?subject=${subjectId}`}>{t("exams.list")}</ButtonLink>} />}
          </Loaded>
        ) : null}
      </div>
    </Page>
  );
}
