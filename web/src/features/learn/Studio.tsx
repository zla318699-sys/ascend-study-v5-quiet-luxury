import { useQuery } from "@tanstack/react-query";
import { Armchair, BookOpenText, Brain, Coffee, Compass, ListChecks, Mountain, Shuffle, Timer, type LucideIcon } from "lucide-react";
import { useMemo, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useSearchParams } from "react-router";
import { api, ApiError, ok, type Schemas } from "@/api/client";
import { cortexQuery, currentSessionQuery, sessionsQuery, universeQuery } from "@/api/queries";
import { useAction } from "@/api/query";
import { settingsQuery } from "@/api/session";
import { Button, ButtonLink, Go } from "@/ds/button";
import { cx } from "@/ds/cx";
import { Choices, Field, Input, RangeInput } from "@/ds/field";
import { Chip, Empty, Loaded, Page, Panel, Skeleton, useErrorText } from "@/ds/layout";
import { Lamp } from "@/ds/mastery";
import { useFormat, useTitle } from "@/i18n/format";

type Mode = Schemas["Study"]["mode"] & string;
const MODES = ["focus", "explore", "revision", "relaxed", "challenge", "exam"] as const satisfies readonly Mode[];
const ICON: Record<Mode, LucideIcon> = { focus: BookOpenText, explore: Compass, revision: Brain, relaxed: Coffee, challenge: Mountain, exam: Timer };

export function Component() {
  const { t } = useTranslation();
  const [params] = useSearchParams();
  const current = useQuery(currentSessionQuery);
  const universe = useQuery(universeQuery);
  const settings = useQuery(settingsQuery);
  const key = params.toString();
  return (
    <Page title={t("study.title")} lead={t("study.lead")}>
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="grid content-start gap-6">
          <Loaded query={current} skeleton={<Skeleton className="h-96" />}>
            {({ session }) =>
              session ? <Open session={session} /> : (
                <Loaded query={universe} skeleton={<Skeleton className="h-96" />}>
                  {(data) => (settings.data ? <Starter key={key} universe={data} settings={settings.data} concept={params.get("concept")} mode={params.get("mode")} /> : <Skeleton className="h-96" />)}
                </Loaded>
              )
            }
          </Loaded>
        </div>
        <div className="grid content-start gap-6">
          <Shortcuts />
          <History />
        </div>
      </div>
    </Page>
  );
}

function Open({ session }: { session: Schemas["StudySessionView"] }) {
  const { t } = useTranslation();
  const title = useTitle();
  const end = useAction(() => ok(api.POST("/api/v1/sessions/{session_id}/abandon", { params: { path: { session_id: session.id } } })), { done: t("study.ended") });
  return (
    <Panel tone="chrome" className="relative overflow-hidden p-7 sm:p-10">
      <div aria-hidden className="tiled pointer-events-none absolute inset-0 opacity-[0.05]" />
      <div className="relative">
        <p className="text-chrome-muted">{t("study.running")}</p>
        <h2 className="mt-1 text-3xl font-light">{title(session.concept.title)}</h2>
        <p className="mt-2 text-chrome-muted">{t("study.runningAt", { step: t(`session.step.${session.step}`) })}</p>
        <div className="mt-7 flex flex-wrap gap-3">
          <ButtonLink to={`/study/${session.id}`} tone="lit" size="lg">{t("study.resume")}</ButtonLink>
          <Button tone="plain" size="lg" className="text-chrome-ink hover:bg-chrome-soft" busy={end.isPending} onClick={() => end.mutate()}>{t("study.end")}</Button>
        </div>
      </div>
    </Panel>
  );
}

/** Where the subject was left: what is weak, then what is being built, then the first concept that is ready. */
function likely(nodes: Schemas["UniverseNode"][], subject: string): string {
  const mine = nodes.filter((node) => node.subject_id === subject);
  const by = (state: string) => mine.find((node) => node.mastery.state === state && (state !== "unseen" || node.ready));
  return (by("weak") ?? by("learning") ?? by("unseen") ?? by("review") ?? mine[0])?.id ?? "";
}

function Starter({ universe, settings, concept: asked, mode: wanted }: {
  universe: Schemas["Universe"]; settings: Schemas["UserSettings"]; concept: string | null; mode: string | null;
}) {
  const { t } = useTranslation();
  const title = useTitle();
  const format = useFormat();
  const navigate = useNavigate();
  const errorText = useErrorText();
  const cortex = useQuery(cortexQuery);
  const target = universe.nodes.find((node) => node.id === asked);
  const first = target?.subject_id ?? universe.subjects.find((item) => item.total)?.subject_id ?? "";
  const [subject, setSubject] = useState(first);
  const [concept, setConcept] = useState(target?.id ?? likely(universe.nodes, first));
  const [mode, setMode] = useState<Mode>(MODES.find((item) => item === wanted) ?? settings.study_mode ?? "focus");
  const [minutes, setMinutes] = useState(settings.session_minutes ?? 30);
  const [goal, setGoal] = useState("");
  const nodes = useMemo(() => universe.nodes.filter((node) => node.subject_id === subject), [universe, subject]);
  const start = useAction((body: Schemas["SessionStart"]) => ok(api.POST("/api/v1/sessions", { body })), {
    quiet: true,
    then: (session) => void navigate(`/study/${session.id}`),
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!concept) return;
    const profile = cortex.data?.profile;
    start.mutate({
      concept_id: concept, mode, minutes, goal: goal.trim(),
      explanation: profile?.explanation ?? "steps", challenge: profile?.challenge ?? "steady",
    });
  };
  return (
    <form onSubmit={submit} className="grid gap-6">
      <Panel title={t("study.what")}>
        <div role="group" aria-label={t("study.subject")} className="scroll-row -mx-5 gap-2 px-5 pb-1 sm:mx-0 sm:flex-wrap sm:px-0">
          {universe.subjects.map((item) => (
            <button
              key={item.subject_id} type="button" aria-pressed={item.subject_id === subject}
              onClick={() => { setSubject(item.subject_id); setConcept(likely(universe.nodes, item.subject_id)); }}
              className={cx("tap rounded-full border px-4 text-sm font-semibold", item.subject_id === subject ? "border-action bg-action text-on-action" : "border-line bg-raised hover:border-edge")}
            >
              {title(item.title)}
            </button>
          ))}
        </div>
        <fieldset className="mt-5">
          <legend className="sr-only">{t("study.concept")}</legend>
          <div className="grid gap-2 sm:grid-cols-2">
            {nodes.map((node) => (
              <label
                key={node.id}
                className={cx(
                  "relative flex min-h-16 cursor-pointer items-center gap-3 rounded-control border px-3.5 py-2.5 has-focus-visible:outline-[2.5px] has-focus-visible:outline-offset-2 has-focus-visible:outline-focus",
                  node.id === concept ? "border-action bg-action-soft shadow-[inset_0_0_0_1px_var(--action)]" : "border-line bg-raised hover:border-edge",
                )}
              >
                <input type="radio" name="concept" value={node.id} checked={node.id === concept} onChange={() => setConcept(node.id)} className="absolute size-px opacity-0" />
                <Lamp state={node.mastery.state} className="size-7" label={false} />
                <span className="min-w-0">
                  <span className="block leading-snug font-semibold">{title(node.title)}</span>
                  <span className="text-xs text-muted">{t(`common.state.${node.mastery.state}`)}{node.ready ? "" : `، ${t("study.notReady")}`}</span>
                </span>
              </label>
            ))}
          </div>
          {nodes.length ? null : <Empty compact title={t("universe.empty")} body={t("universe.emptyBody")} />}
        </fieldset>
      </Panel>
      <Panel title={t("study.how")}>
        <Choices
          silent look="cards" legend={t("study.how")} value={mode} onChange={setMode}
          options={MODES.map((item) => {
            const Icon = ICON[item];
            return { value: item, label: t(`common.mode.${item}`), hint: t(`common.modeHelp.${item}`), icon: <Icon aria-hidden className="size-6 shrink-0 self-start text-action-ink" strokeWidth={1.5} /> };
          })}
        />
        <div className="mt-6 grid gap-6 sm:grid-cols-2">
          <RangeInput label={t("study.minutes")} min={5} max={90} step={5} value={minutes} onChange={setMinutes} show={format.duration(minutes)} />
          <Field label={t("study.goal")} optional hint={t("study.goalHint")}><Input maxLength={300} value={goal} onChange={(event) => setGoal(event.target.value)} /></Field>
        </div>
      </Panel>
      {start.error ? (
        <p role="alert" className="text-bad">{start.error instanceof ApiError && start.error.code === "not_enough_questions" ? t("study.noQuestions") : errorText(start.error)}</p>
      ) : null}
      <div className="sticky bottom-[calc(5rem+env(safe-area-inset-bottom))] z-10 lg:static">
        <Button type="submit" tone="primary" size="lg" className="w-full shadow-lift sm:w-auto" busy={start.isPending} disabled={!concept}>{t("study.start")}</Button>
      </div>
    </form>
  );
}

function Shortcuts() {
  const { t } = useTranslation();
  const items = [
    { to: "/practice", icon: Shuffle, name: t("study.practice"), body: t("study.practiceBody") },
    { to: "/questions", icon: ListChecks, name: t("study.bank"), body: t("study.bankBody") },
    { to: "/room", icon: Armchair, name: t("study.room"), body: t("study.roomBody") },
  ];
  return (
    <ul className="grid gap-2 sm:grid-cols-3 xl:grid-cols-1">
      {items.map((item) => (
        <li key={item.to}>
          <Go to={item.to} className="paper flex h-full items-center gap-4 rounded-card p-4 text-text no-underline hover:shadow-lift">
            <item.icon aria-hidden className="size-7 shrink-0 text-accent-ink" strokeWidth={1.4} />
            <span><span className="block font-semibold">{item.name}</span><span className="block text-sm text-muted">{item.body}</span></span>
          </Go>
        </li>
      ))}
    </ul>
  );
}

function History() {
  const { t } = useTranslation();
  const title = useTitle();
  const format = useFormat();
  const query = useQuery(sessionsQuery);
  return (
    <Panel title={t("study.history")}>
      <Loaded query={query} compact>
        {({ items }) =>
          items.length ? (
            <ul className="divide-y divide-line">
              {items.slice(0, 8).map((item) => (
                <li key={item.id} className="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
                  <Go to={`/concepts/${item.concept_id}`} className="min-w-0 rounded-xs text-text no-underline hover:text-action-ink">
                    <span className="block leading-snug font-semibold">{title(item.concept_title)}</span>
                    <span className="text-xs text-muted">{t(`common.mode.${item.mode}`)}، {format.relative(item.started_at)}، {format.duration(item.minutes)}</span>
                  </Go>
                  <Chip tone={item.status === "completed" ? "good" : "plain"}>{t(`study.status.${item.status}`)}</Chip>
                </li>
              ))}
            </ul>
          ) : <Empty compact title={t("study.noHistory")} />
        }
      </Loaded>
    </Panel>
  );
}

