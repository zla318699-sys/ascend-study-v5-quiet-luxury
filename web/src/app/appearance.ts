import { useSyncExternalStore } from "react";
import type { Schemas } from "@/api/client";
import { digits } from "@/i18n/digits";
import tokens from "@/ds/tokens.json";

type Settings = Required<Schemas["UserSettings"]>;
export type Palette = Settings["palette"];
export type Theme = Settings["theme"];
export type Mode = "light" | "dark";
export type Look = Pick<Settings, "palette" | "theme" | "motion" | "locale" | "digits" | "graphics" | "nova_enabled" | "pinned_labels" | "room_scene">;

export const PALETTES = ["heritage", "serenity", "cocoa", "golden", "espresso", "ocean"] as const satisfies readonly Palette[];
const KEY = "ascend.look";
const fallback: Look = {
  palette: "heritage",
  theme: "system",
  motion: "system",
  locale: "ar",
  digits: "latin",
  graphics: "auto",
  nova_enabled: true,
  pinned_labels: true,
  room_scene: true,
};

const night = matchMedia("(prefers-color-scheme: dark)");
const still = matchMedia("(prefers-reduced-motion: reduce)");
const listeners = new Set<() => void>();
let look: Look = read();

function read(): Look {
  try {
    const kept = JSON.parse(localStorage.getItem(KEY) ?? "{}") as Partial<Look>;
    return { ...fallback, ...kept };
  } catch {
    return fallback;
  }
}

function resolve(theme: Theme): Mode {
  return theme === "dark" || (theme === "system" && night.matches) ? "dark" : "light";
}

function paint(): void {
  const root = document.documentElement;
  root.dataset.palette = look.palette;
  root.dataset.mode = resolve(look.theme);
  if (look.motion === "system") delete root.dataset.motion;
  else root.dataset.motion = look.motion;
  digits.arabic = look.digits === "arabic";
  const canvas = tokens[look.palette][resolve(look.theme)].canvas;
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", canvas);
}

/** Applies at once and remembers the look on this device. Only appearance and language are ever stored here. */
export function setLook(patch: Partial<Look>): void {
  const next = { ...look, ...patch };
  if ((Object.keys(next) as (keyof Look)[]).every((key) => next[key] === look[key])) return;
  look = next;
  try {
    localStorage.setItem(KEY, JSON.stringify(look));
  } catch {
    // Private windows may refuse storage; the look still applies for this visit.
  }
  paint();
  for (const listener of listeners) listener();
}

export function lookOf(settings: Schemas["UserSettings"]): Partial<Look> {
  const keys = Object.keys(fallback) as (keyof Look)[];
  return Object.fromEntries(keys.flatMap((key) => (settings[key] === undefined ? [] : [[key, settings[key]]])));
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export const currentLook = (): Look => look;
export const useLook = (): Look => useSyncExternalStore(subscribe, currentLook);

export function useMode(): Mode {
  const { theme } = useLook();
  const system = useMedia(night);
  return theme === "system" ? (system ? "dark" : "light") : theme;
}

/** True when decorative movement must stop. Functional state changes still show, without travel. */
export function useCalm(): boolean {
  const { motion } = useLook();
  const system = useMedia(still);
  return motion === "reduced" || (motion === "system" && system);
}

export const isCalm = (): boolean => look.motion === "reduced" || (look.motion === "system" && still.matches);

function useMedia(query: MediaQueryList): boolean {
  return useSyncExternalStore(
    (listener) => {
      query.addEventListener("change", listener);
      return () => query.removeEventListener("change", listener);
    },
    () => query.matches,
  );
}

night.addEventListener("change", () => look.theme === "system" && paint());
paint();
