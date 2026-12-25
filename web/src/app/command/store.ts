import { useSyncExternalStore } from "react";

/** The command center opens from the bar, from NOVA and from Ctrl K, so its state lives outside all three. */
let opened: { text: string } | null = null;
const watchers = new Set<() => void>();

function set(next: typeof opened): void {
  opened = next;
  for (const watcher of watchers) watcher();
}

export const command = {
  open: (text = "") => set({ text }),
  close: () => set(null),
};

export function useCommand(): { text: string } | null {
  return useSyncExternalStore(
    (watcher) => {
      watchers.add(watcher);
      return () => watchers.delete(watcher);
    },
    () => opened,
  );
}
