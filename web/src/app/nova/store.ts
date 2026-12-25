import { useSyncExternalStore } from "react";
import type { NovaState } from "./Orb";

let state: NovaState = "idle";
let timer: ReturnType<typeof setTimeout> | undefined;
const watchers = new Set<() => void>();

/** What NOVA is doing, set by whatever just happened. Every state but idle fades back on its own. */
export function setNova(next: NovaState, hold = 3200): void {
  clearTimeout(timer);
  state = next;
  if (next !== "idle" && hold) timer = setTimeout(() => setNova("idle"), hold);
  for (const watcher of watchers) watcher();
}

export function useNova(): NovaState {
  return useSyncExternalStore(
    (watcher) => {
      watchers.add(watcher);
      return () => watchers.delete(watcher);
    },
    () => state,
  );
}
