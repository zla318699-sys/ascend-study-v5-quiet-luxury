import { useQuery } from "@tanstack/react-query";
import { X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { homeQuery } from "@/api/queries";
import { useLook } from "@/app/appearance";
import { command } from "@/app/command/store";
import { advicePath } from "@/app/paths";
import { useSaveLook } from "@/app/shell/look";
import { Button, ButtonLink, IconButton } from "@/ds/button";
import { Input } from "@/ds/field";
import { useTitle } from "@/i18n/format";
import { Reasons } from "@/ds/reasons";
import { useAdvice } from "@/api/advice";
import { Orb } from "./Orb";
import { setNova, useNova } from "./store";

/** The companion beside the search. It only ever says what the rules decided and why, and it can be switched off. */
export function Nova() {
  const { t } = useTranslation();
  const { nova_enabled: enabled } = useLook();
  const state = useNova();
  const [open, setOpen] = useState(false);
  const button = useRef<HTMLButtonElement>(null);
  const close = () => {
    setOpen(false);
    setNova("idle");
    button.current?.focus();
  };
  if (!enabled) return null;
  return (
    <div className="relative" onKeyDown={(event) => event.key === "Escape" && open && close()}>
      <button
        ref={button}
        type="button"
        aria-expanded={open}
        aria-label={`${t("shell.nova.open")}، ${t(`shell.nova.state.${state}`)}`}
        onClick={() => {
          setOpen(!open);
          setNova(open ? "idle" : "explaining", 1800);
        }}
        className="tap grid size-12 place-items-center rounded-full hover:bg-action-soft"
      >
        <Orb state={state} className="h-11 w-10" />
      </button>
      {open ? <Talk onClose={close} /> : null}
    </div>
  );
}

function Talk({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation();
  const title = useTitle();
  const advice = useAdvice();
  const save = useSaveLook();
  const { data } = useQuery(homeQuery);
  const [text, setText] = useState("");
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => box.current?.focus(), []);
  const best = data?.student?.recommendations[0];
  const world = data?.student?.world.filter((item) => item.attempts > 0).slice(0, 4) ?? [];
  return (
    <div
      ref={box}
      role="dialog"
      aria-label={t("shell.nova.name")}
      tabIndex={-1}
      className="glass fixed inset-x-3 top-17 max-h-[calc(100dvh-10rem)] overflow-y-auto rounded-sheet p-5 outline-none sm:absolute sm:inset-x-auto sm:end-0 sm:top-[calc(100%+0.5rem)] sm:max-h-[min(38rem,80dvh)] sm:w-92"
    >
      <div className="flex items-center justify-between">
        <h2 className="text-lg">{t("shell.nova.name")}</h2>
        <IconButton icon={X} label={t("common.do.close")} onClick={onClose} className="-me-2 -mt-1" />
      </div>
      <p className="text-sm text-muted">{t("shell.nova.intro")}</p>
      <form
        className="mt-4 flex gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          onClose();
          command.open(text);
        }}
      >
        <Input
          aria-label={t("shell.nova.ask")}
          placeholder={t("shell.nova.ask")}
          value={text}
          onFocus={() => setNova("listening", 0)}
          onBlur={() => setNova("idle")}
          onChange={(event) => setText(event.target.value)}
        />
        <Button type="submit" tone="primary" disabled={!text.trim()}>{t("common.do.start")}</Button>
      </form>
      <div className="mt-5 border-t border-line pt-4">
        <h3 className="text-sm text-muted">{t("shell.nova.next")}</h3>
        {best ? (
          <>
            <p className="mt-1 font-semibold">{advice(best)}</p>
            <Reasons reasons={best.reasons} open className="mt-1.5" />
            <ButtonLink to={advicePath(best.kind, best.target)} tone="primary" size="sm" className="mt-3" onClick={onClose}>{t("common.do.start")}</ButtonLink>
          </>
        ) : (
          <p className="mt-1 text-sm">{t("shell.nova.nothing")}</p>
        )}
      </div>
      {world.length ? (
        <div className="mt-5 border-t border-line pt-4">
          <h3 className="text-sm text-muted">{t("shell.nova.how")}</h3>
          <ul className="mt-1 grid gap-0.5 text-sm">
            {world.map((item) => <li key={item.subject_id}>{t("shell.nova.howLine", { title: title(item.title), mastered: item.mastered, total: item.total })}</li>)}
          </ul>
        </div>
      ) : null}
      <div className="mt-5 flex items-center justify-between gap-3 border-t border-line pt-3">
        <p className="text-xs text-muted">{t("shell.nova.quiet")}</p>
        <Button tone="plain" size="sm" onClick={() => save({ nova_enabled: false })}>{t("shell.nova.off")}</Button>
      </div>
    </div>
  );
}
