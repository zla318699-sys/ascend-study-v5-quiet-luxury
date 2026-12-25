import { useSyncExternalStore } from "react";

export interface Toast {
  id: number;
  tone: "good" | "bad" | "plain";
  text?: string;
  error?: Error;
  action?: { label: string; run: () => void };
}

let items: Toast[] = [];
let next = 1;
const listeners = new Set<() => void>();

function publish(change: Toast[]): void {
  items = change;
  for (const listener of listeners) listener();
}

function push(item: Omit<Toast, "id">, stay: number): number {
  const id = next++;
  publish([...items.slice(-2), { ...item, id }]);
  if (stay) setTimeout(() => toast.dismiss(id), stay);
  return id;
}

/** Short messages that need no answer. Errors stay longer; anything with an action stays until it is used or closed. */
export const toast = {
  show: (text: string, action?: Toast["action"]) => push({ tone: "good", text, ...(action && { action }) }, action ? 12_000 : 4_500),
  note: (text: string, action?: Toast["action"]) => push({ tone: "plain", text, ...(action && { action }) }, action ? 0 : 5_000),
  error: (error: Error) => push({ tone: "bad", error }, 8_000),
  dismiss: (id: number) => publish(items.filter((item) => item.id !== id)),
};

export function useToasts(): Toast[] {
  return useSyncExternalStore(
    (listener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    () => items,
  );
}
