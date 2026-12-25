import { useSyncExternalStore } from "react";

interface InstallPrompt extends Event {
  prompt(): Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

let waiting: InstallPrompt | null = null;
let installed = matchMedia("(display-mode: standalone)").matches;
const watchers = new Set<() => void>();
const tell = () => watchers.forEach((watcher) => watcher());

addEventListener("beforeinstallprompt", (event) => {
  event.preventDefault();
  waiting = event as InstallPrompt;
  tell();
});
addEventListener("appinstalled", () => {
  waiting = null;
  installed = true;
  tell();
});

export type InstallState = "installed" | "ready" | "manual";

export function useInstall(): { state: InstallState; install: () => Promise<void> } {
  const state = useSyncExternalStore(
    (watcher) => {
      watchers.add(watcher);
      return () => watchers.delete(watcher);
    },
    (): InstallState => (installed ? "installed" : waiting ? "ready" : "manual"),
  );
  return {
    state,
    install: async () => {
      await waiting?.prompt();
      waiting = null;
      tell();
    },
  };
}
