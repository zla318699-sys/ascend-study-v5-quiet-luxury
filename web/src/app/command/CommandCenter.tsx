import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { BookOpenText, CornerDownLeft, FileText, Layers, Search as SearchIcon, StickyNote, Wand, Waypoints, type LucideIcon } from "lucide-react";
import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import { api, ok, type Schemas } from "@/api/client";
import { homeQuery } from "@/api/queries";
import { useAction } from "@/api/query";
import { useMe } from "@/api/session";
import { nextPath, pagePath } from "@/app/paths";
import { setNova } from "@/app/nova/store";
import { useSaveLook } from "@/app/shell/look";
import { placesFor } from "@/app/shell/nav";
import { Button, ButtonLink } from "@/ds/button";
import { cx } from "@/ds/cx";
import { Dialog } from "@/ds/dialog";
import { useErrorText } from "@/ds/layout";
import { Reasons } from "@/ds/reasons";
import { toast } from "@/ds/toast";
import { useFormat, useTitle } from "@/i18n/format";
import type { Words } from "@/i18n";
import { NextTitle } from "@/features/home/next";

type Suggestion = Schemas["Suggestion"];

interface Option {
  id: string;
  group: string;
  icon: LucideIcon;
  title: string;
  detail?: string;
  run: () => void;
}

const EXAMPLES = ["due", "next", "how", "exam", "plan", "dark"] as const satisfies readonly (keyof Words["shell"]["command"]["examples"])[];

export default function CommandCenter({ open, initial, onClose }: { open: boolean; initial: string; onClose: () => void }) {
  const { t } = useTranslation();
  const title = useTitle();
  const navigate = useNavigate();
  const save = useSaveLook();
  const { role } = useMe();
  const student = role === "student";
  const describe = useIntentText();
  const [text, setText] = useState(initial);
  const asked = useDebounced(text.trim(), 220);
  const [at, setAt] = useState(0);
  const [pending, setPending] = useState<Suggestion | null>(null);
  const [answer, setAnswer] = useState<"next" | "how" | null>(null);
  const list = useId();
  const field = useRef<HTMLInputElement>(null);
  const ready = asked.length >= 2;

  const understood = useQuery({
    queryKey: ["command", asked],
    queryFn: ({ signal }) => ok(api.POST("/api/v1/command", { body: { text: asked }, signal })),
    enabled: open && ready && student,
    placeholderData: keepPreviousData,
    staleTime: 60_000,
  });
  const found = useQuery({
    queryKey: ["search", asked],
    queryFn: ({ signal }) => ok(api.GET("/api/v1/search", { signal, params: { query: { q: asked } } })),
    enabled: open && ready,
    placeholderData: keepPreviousData,
  });

  const go = (path: string) => {
    onClose();
    void navigate(path);
  };
  const run = useAction((token: string) => ok(api.POST("/api/v1/command/run", { body: { token } })), {
    done: (outcome) => (outcome.kind === "plan" ? t("shell.command.done.plan", { count: outcome.planned ?? 0 }) : t(`shell.command.done.${outcome.kind}`)),
    then: (outcome) => {
      setNova("success");
      if (outcome.kind === "study") go(`/study/${outcome.session_id}`);
      else if (outcome.kind === "exam") go(`/exams?open=${outcome.exam_id}`);
      else if (outcome.kind === "exam_date") go("/plan/exam-dates");
      else go(outcome.kind === "plan" ? "/plan" : "/study");
    },
    failed: () => setPending(null),
  });

  const act = (suggestion: Suggestion) => {
    const { intent } = suggestion;
    if (suggestion.confirm_token) return setPending(suggestion);
    if (intent.kind === "open") return go(pagePath(intent.page, intent.subject_id, intent.lab_id));
    if (intent.kind === "appearance") {
      save({ ...(intent.palette && { palette: intent.palette }), ...(intent.theme && { theme: intent.theme }) });
      toast.show(t("shell.command.done.appearance"));
      return onClose();
    }
    setAnswer(intent.kind === "how_am_i" ? "how" : "next");
  };

  const options: Option[] = [];
  if (ready && !answer) {
    for (const [index, item] of (student ? understood.data?.suggestions ?? [] : []).entries())
      options.push({ id: `a${index}`, group: t("shell.command.actions"), icon: Wand, title: describe(item), run: () => act(item) });
    for (const place of placesFor(role).filter((place) => t(`shell.nav.${place.label}`).includes(asked)))
      options.push({ id: place.to, group: t("shell.command.pages"), icon: place.icon, title: t(`shell.nav.${place.label}`), run: () => go(place.to) });
    const results = found.data;
    const group = t("shell.command.results");
    for (const item of results?.subjects ?? [])
      options.push({ id: item.id, group, icon: Layers, title: title(item.title), run: () => go(student ? `/universe/${item.id}` : `/studio/content/${item.id}`) });
    for (const item of results?.concepts ?? [])
      options.push({ id: item.id, group, icon: Waypoints, title: title(item.title), run: () => go(`/concepts/${item.id}`) });
    for (const hit of results?.pages ?? [])
      options.push({
        id: `${hit.document_id}-${hit.page_number}`, group, icon: FileText, title: hit.document_title,
        detail: `${t("common.source.page", { page: hit.page_number })}: ${hit.snippet.join("")}`,
        run: () => go(`/library/${hit.document_id}?page=${hit.page_number}`),
      });
    for (const note of results?.notes ?? [])
      options.push({ id: note.id, group, icon: StickyNote, title: note.body.slice(0, 90), run: () => go(`/notes?open=${note.id}`) });
  } else if (!answer) {
    if (student)
      for (const key of EXAMPLES)
        options.push({
          id: key, group: t("shell.command.recent"), icon: BookOpenText, title: t(`shell.command.examples.${key}`),
          run: () => setText(t(`shell.command.examples.${key}`)),
        });
    for (const place of placesFor(role))
      options.push({ id: place.to, group: t("shell.command.pages"), icon: place.icon, title: t(`shell.nav.${place.label}`), run: () => go(place.to) });
  }
  const current = Math.min(at, Math.max(0, options.length - 1));
  const settled = ready && !understood.isFetching && !found.isFetching && asked === text.trim();

  const onKey = (event: KeyboardEvent) => {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const step = event.key === "ArrowDown" ? 1 : -1;
      const next = (current + step + options.length) % Math.max(1, options.length);
      setAt(next);
      document.getElementById(`${list}-${next}`)?.scrollIntoView({ block: "nearest" });
    } else if (event.key === "Enter") {
      event.preventDefault();
      options[current]?.run();
    }
  };

  return (
    <Dialog open={open} onClose={onClose} title={t("shell.command.title")} bare wide>
      <div className="sticky top-0 z-10 flex items-center gap-3 border-b border-line bg-surface px-5">
        <SearchIcon aria-hidden className="size-5 text-muted" strokeWidth={1.75} />
        <input
          ref={field}
          autoFocus
          dir="auto"
          role="combobox"
          aria-expanded={options.length > 0}
          aria-controls={list}
          aria-activedescendant={options.length ? `${list}-${current}` : undefined}
          aria-label={t("shell.command.open")}
          autoComplete="off"
          maxLength={120}
          value={text}
          placeholder={t("shell.command.placeholder")}
          onChange={(event) => { setText(event.target.value); setAt(0); setPending(null); setAnswer(null); }}
          onKeyDown={onKey}
          className="h-16 min-w-0 flex-1 bg-transparent text-lg outline-none placeholder:text-muted/80"
        />
        <Button tone="plain" size="sm" onClick={onClose}>{t("common.do.close")}</Button>
      </div>
      {pending ? (
        <div className="p-6">
          <p className="text-sm text-muted">{t("shell.command.sure")}</p>
          <p className="mt-1 text-xl">{describe(pending)}</p>
          <div className="mt-5 flex gap-3">
            <Button autoFocus tone="primary" busy={run.isPending} onClick={() => pending.confirm_token && run.mutate(pending.confirm_token)}>{t("shell.command.confirm")}</Button>
            <Button onClick={() => { setPending(null); field.current?.focus(); }}>{t("common.do.cancel")}</Button>
          </div>
        </div>
      ) : answer ? (
        <Answer kind={answer} onDone={onClose} />
      ) : (
        <>
          <ul id={list} role="listbox" aria-label={t("shell.command.title")} onPointerDown={(event) => event.pointerType === "mouse" && event.preventDefault()} className="max-h-[min(26rem,60dvh)] overflow-y-auto p-2.5">
            {options.map((option, index) => (
              <li key={`${option.group}-${option.id}`} role="presentation">
                {option.group !== options[index - 1]?.group ? <p aria-hidden className="px-3 pt-3 pb-1 text-xs text-muted">{option.group}</p> : null}
                <div
                  id={`${list}-${index}`}
                  role="option"
                  aria-selected={index === current}
                  onPointerMove={() => setAt(index)}
                  onClick={option.run}
                  className={cx("flex min-h-12 cursor-pointer items-center gap-3 rounded-control px-3 py-2", index === current && "bg-action-soft")}
                >
                  <option.icon aria-hidden className="size-5 text-action-ink" strokeWidth={1.75} />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate font-semibold"><bdi>{option.title}</bdi></span>
                    {option.detail ? <span className="block truncate text-sm text-muted">{option.detail}</span> : null}
                  </span>
                  {index === current ? <CornerDownLeft aria-hidden className="size-4 text-muted ltr:-scale-x-100" /> : null}
                </div>
              </li>
            ))}
            {settled && !options.length ? <li className="px-4 py-8 text-center text-muted">{student ? t("shell.command.nothing") : t("shell.command.noMatch", { q: asked })}</li> : null}
          </ul>
          <Trouble error={understood.error ?? found.error} />
          {student ? <p className="border-t border-line px-6 py-3 text-sm text-muted">{t("shell.command.help")}</p> : null}
        </>
      )}
    </Dialog>
  );
}

function Trouble({ error }: { error: Error | null }) {
  const text = useErrorText();
  return error ? <p role="alert" className="px-6 pb-4 text-sm text-bad">{text(error)}</p> : null;
}

function Answer({ kind, onDone }: { kind: "next" | "how"; onDone: () => void }) {
  const { t } = useTranslation();
  const title = useTitle();
  const format = useFormat();
  const { data } = useQuery(homeQuery);
  const student = data?.student;
  if (!student) return <p className="p-6 text-muted">{t("common.loading")}</p>;
  if (kind === "next")
    return (
      <div className="p-6">
        <p className="text-sm text-muted">{t("shell.nova.next")}</p>
        <p className="mt-1 text-xl"><NextTitle next={student.next_action} /></p>
        <Reasons reasons={student.next_action.reasons} open className="mt-2" />
        <ButtonLink tone="primary" to={nextPath(student.next_action)} onClick={onDone} className="mt-5">{t("common.do.start")}</ButtonLink>
      </div>
    );
  return (
    <div className="p-6">
      <p className="text-sm text-muted">{t("shell.nova.how")}</p>
      <ul className="mt-2 grid gap-2">
        {student.world.map((item) => (
          <li key={item.subject_id} className="flex justify-between gap-4 border-b border-line pb-2">
            <span>{title(item.title)}</span>
            <span className="num text-muted">
              {t("common.of", { done: item.mastered, total: item.total })}
              {item.accuracy === null ? "" : `، ${format.share(item.accuracy)}`}
            </span>
          </li>
        ))}
      </ul>
      <ButtonLink to="/cortex" onClick={onDone} className="mt-5">{t("common.do.details")}</ButtonLink>
    </div>
  );
}

function useIntentText(): (suggestion: Suggestion) => string {
  const { t } = useTranslation();
  const title = useTitle();
  const format = useFormat();
  return ({ intent, title: name }) => {
    switch (intent.kind) {
      case "open":
        return t("shell.command.intent.open", {
          page: [t(`shell.command.page.${intent.page}`), intent.lab_id ? t(`common.lab.${intent.lab_id}`) : title(name)].filter(Boolean).join("، "),
        });
      case "study":
        return t("shell.command.intent.study", { title: title(name) });
      case "exam":
        return t("shell.command.intent.exam", {
          questions: t("common.unit.questions", { count: intent.question_count ?? 10 }),
          minutes: t("common.unit.minutes", { count: intent.minutes ?? 15 }),
          title: title(name),
        });
      case "plan":
        return t("shell.command.intent.plan", { days: t("common.unit.days", { count: intent.days ?? 7 }) });
      case "exam_date":
        return t("shell.command.intent.exam_date", { title: title(name), date: format.day(intent.exam_on) });
      case "appearance":
        return [
          t("shell.command.intent.appearance"),
          intent.palette && t(`shell.palette.${intent.palette}`),
          intent.theme && t(`shell.theme.${intent.theme}`),
        ].filter(Boolean).join("، ");
      default:
        return t(`shell.command.intent.${intent.kind ?? "what_next"}`);
    }
  };
}

function useDebounced(value: string, wait: number): string {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), wait);
    return () => clearTimeout(timer);
  }, [value, wait]);
  return settled;
}
