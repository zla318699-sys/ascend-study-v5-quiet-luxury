import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router";
import { api, ok } from "@/api/client";
import { Button, ButtonLink } from "@/ds/button";
import { Empty, Loaded, Page, Panel, Skeleton } from "@/ds/layout";
import { Reasons } from "@/ds/reasons";
import { ConceptSelect, SubjectSelect } from "@/features/shared/pick";
import { Try } from "./question/Try";

export function Component() {
  const { t } = useTranslation();
  const [params, setParams] = useSearchParams();
  const subject = params.get("subject") ?? "";
  const concept = params.get("concept") ?? "";
  const [round, setRound] = useState(0);
  const [tally, setTally] = useState({ done: 0, right: 0 });
  const [answered, setAnswered] = useState(false);
  const query = useQuery({
    queryKey: ["practice-next", subject, concept, round],
    queryFn: ({ signal }) => ok(api.GET("/api/v1/practice/next", { signal, params: { query: { ...(subject && { subject_id: subject }), ...(concept && { concept_id: concept }) } } })),
    staleTime: Infinity,
    gcTime: 0,
  });
  const turn = () => {
    setAnswered(false);
    setRound(round + 1);
    scrollTo({ top: 0 });
  };
  const narrow = (next: Record<string, string>) => {
    setAnswered(false);
    setParams(Object.fromEntries(Object.entries(next).filter(([, value]) => value)), { replace: true });
  };
  return (
    <Page title={t("practice.title")} lead={t("practice.lead")} width="text">
      <div className="mb-6 grid gap-4 sm:grid-cols-2">
        <SubjectSelect label={t("study.subject")} all={t("practice.all")} value={subject} onChange={(id) => narrow({ subject: id })} />
        {subject ? <ConceptSelect label={t("study.concept")} all={t("bank.allConcepts")} subject={subject} value={concept} onChange={(id) => narrow({ subject, concept: id })} /> : null}
      </div>
      {tally.done ? <p role="status" className="num mb-4 text-sm text-muted">{t("practice.tally", tally)}</p> : null}
      <Loaded query={query} skeleton={<Skeleton className="h-96" />}>
        {({ question, reasons }) =>
          question ? (
            <Panel>
              {reasons.length && !answered ? <Reasons reasons={reasons} className="mb-3" /> : null}
              <Try
                key={`${question.id}-${round}`} question={question}
                onDone={(outcome) => { setAnswered(true); setTally({ done: tally.done + 1, right: tally.right + Number(outcome.feedback.result === "correct") }); }}
                after={<Button tone="primary" size="lg" onClick={turn}>{t("practice.next")}</Button>}
              />
            </Panel>
          ) : <Empty title={t("practice.none")} body={t("practice.noneBody")} action={<ButtonLink to="/study">{t("study.title")}</ButtonLink>} />
        }
      </Loaded>
    </Page>
  );
}
