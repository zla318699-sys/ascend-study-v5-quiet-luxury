import { Pause, Play, RotateCcw, StepBack, StepForward } from "lucide-react";
import { useEffect, useEffectEvent, useState, type KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";
import { Button, IconButton } from "./button";
import { cx } from "./cx";

export const SPEEDS = [0.5, 1, 1.5, 2] as const;
export type Speed = (typeof SPEEDS)[number];

export interface Player {
  /** 0 is the untouched picture; `length` is the last step. */
  at: number;
  length: number;
  playing: boolean;
  speed: Speed;
  seek: (at: number) => void;
  next: () => void;
  back: () => void;
  reset: () => void;
  toggle: () => void;
  setSpeed: (speed: Speed) => void;
}

/** Plays a fixed list of steps. `pause(at)` says how long the learner needs to read what step `at` shows. */
export function usePlayer(length: number, pause: (at: number) => number = () => 2400, start = 0): Player {
  const [at, setAt] = useState(start);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState<Speed>(1);
  const go = (to: number) => setAt(Math.max(0, Math.min(length, to)));
  const tick = useEffectEvent(() => {
    go(at + 1);
    if (at + 1 >= length) setPlaying(false);
  });
  const wait = playing ? (at === 0 ? 350 : pause(at)) / speed : null;
  useEffect(() => {
    if (wait === null) return;
    const timer = setTimeout(tick, wait);
    return () => clearTimeout(timer);
  }, [wait, at]);
  return {
    at, length, playing, speed, setSpeed,
    seek: (to) => { setPlaying(false); go(to); },
    next: () => { setPlaying(false); go(at + 1); },
    back: () => { setPlaying(false); go(at - 1); },
    reset: () => { setPlaying(false); setAt(0); },
    toggle: () => {
      if (!playing && at >= length) setAt(0);
      setPlaying(!playing);
    },
  };
}

/** Space plays, arrows step along the reading direction, Home and End jump. Inputs keep their own keys. */
export function transportKeys(player: Player) {
  return (event: KeyboardEvent) => {
    if (event.defaultPrevented || event.ctrlKey || event.metaKey || event.altKey) return;
    if ((event.target as HTMLElement).closest("input, textarea, select, button, a, [role=tab], [contenteditable]")) return;
    const ahead = document.documentElement.dir === "rtl" ? "ArrowLeft" : "ArrowRight";
    const behind = document.documentElement.dir === "rtl" ? "ArrowRight" : "ArrowLeft";
    const act = { " ": player.toggle, [ahead]: player.next, [behind]: player.back, Home: player.reset, End: () => player.seek(player.length) }[event.key];
    if (!act) return;
    event.preventDefault();
    act();
  };
}

export function Transport({ player, name, className }: { player: Player; name: string; className?: string }) {
  const { t } = useTranslation();
  const { at, length, playing, speed } = player;
  return (
    <div role="group" aria-label={t("common.player.label", { name })} className={cx("flex flex-wrap items-center gap-x-3 gap-y-1", className)}>
      <div className="flex items-center">
        <Button tone="primary" size="sm" icon={playing ? Pause : Play} onClick={player.toggle} className="me-1">
          {playing ? t("common.player.pause") : at >= length ? t("common.player.replay") : t("common.player.play")}
        </Button>
        <IconButton icon={StepBack} flip label={t("common.player.back")} disabled={at === 0} onClick={player.back} />
        <IconButton icon={StepForward} flip label={t("common.player.next")} disabled={at >= length} onClick={player.next} />
        <IconButton icon={RotateCcw} label={t("common.player.reset")} disabled={at === 0} onClick={player.reset} />
      </div>
      <input
        type="range" min={0} max={length} value={at} aria-label={t("common.player.timeline")}
        aria-valuetext={t("common.of", { done: at, total: length })}
        onChange={(event) => player.seek(Number(event.target.value))}
        className="h-11 min-w-24 flex-1 accent-(--action)"
      />
      <span aria-hidden className="num text-sm text-muted">{t("common.of", { done: at, total: length })}</span>
      <label className="flex min-h-11 items-center gap-1.5 text-sm text-muted">
        <span className="sr-only">{t("common.player.speed")}</span>
        <select value={speed} onChange={(event) => player.setSpeed(Number(event.target.value) as Speed)} className="num min-h-11 rounded-control bg-transparent px-2 font-semibold text-text">
          {SPEEDS.map((value) => <option key={value} value={value}>{value}×</option>)}
        </select>
      </label>
    </div>
  );
}
