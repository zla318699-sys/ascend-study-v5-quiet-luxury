import type { Schemas } from "@/api/client";
import type { Answer } from "@/features/learn/question/AnswerInput";

type Item = Schemas["ExamItem"];
type Save = Schemas["ExamAnswerSave"];
type Receipt = Schemas["AnswerReceipt"];

export interface Entry {
  answer: Answer | null;
  confidence: number | null;
  flagged: boolean;
  /** Counts the learner's changes. The server keeps the highest one it has seen. */
  revision: number;
  /** The highest revision the server has confirmed. */
  saved: number;
}
export type Status = "saved" | "saving" | "waiting";
export interface Snapshot {
  entries: Record<string, Entry>;
  status: Status;
}

/** An empty answer is no answer: it is stored as blank, not as a wrong attempt. */
export function meant(answer: Answer | null): Answer | null {
  if (!answer) return null;
  const filled = (values: object) => Object.values(values).some((value) => String(value ?? "").trim());
  switch (answer.kind) {
    case "mcq": return answer.option_ids.length ? answer : null;
    case "cloze": return filled(answer.blanks) ? answer : null;
    case "matching": return filled(answer.pairs) ? answer : null;
    case "code_trace": return filled(answer.fields) ? answer : null;
    case "short": return answer.text.trim() ? answer : null;
    case "sql": return answer.sql.trim() ? answer : null;
    default: return answer;
  }
}

/**
 * Autosave for a timed exam. One question is sent at a time and always with its latest content; an answer counts as
 * saved only when the server says so. A lost connection keeps everything here and tries again.
 */
export class Saver {
  private snapshot: Snapshot;
  private readonly listeners = new Set<() => void>();
  private timer: ReturnType<typeof setTimeout> | undefined;
  private busy = false;
  private wait = 0;

  constructor(
    items: readonly Item[],
    private readonly send: (question: string, body: Save) => Promise<Receipt>,
    /** Says whether a failure is final. A closed exam is; a lost connection is not. */
    private readonly onRefused: (error: unknown) => boolean,
    private readonly delay = 700,
  ) {
    this.snapshot = {
      status: "saved",
      entries: Object.fromEntries(items.map((item) => [item.question.id, { answer: item.answer, confidence: item.confidence, flagged: item.flagged, revision: item.revision, saved: item.revision }])),
    };
  }

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  read = (): Snapshot => this.snapshot;

  change(question: string, patch: Partial<Pick<Entry, "answer" | "confidence" | "flagged">>): void {
    const now = this.snapshot.entries[question];
    if (!now) return;
    this.put(question, { ...now, ...patch, revision: now.revision + 1 }, "saving");
    clearTimeout(this.timer);
    this.timer = setTimeout(() => void this.flush(), this.delay);
  }

  /** Sends whatever is not confirmed yet. Resolves to true when nothing is left. */
  async flush(): Promise<boolean> {
    clearTimeout(this.timer);
    if (this.busy) return false;
    this.busy = true;
    try {
      for (let next = this.pending(); next; next = this.pending()) {
        const [question, entry] = next;
        const receipt = await this.send(question, {
          answer: meant(entry.answer), confidence: entry.confidence, flagged: entry.flagged, revision: entry.revision,
        });
        const latest = this.snapshot.entries[question];
        if (latest) this.put(question, { ...latest, saved: Math.max(latest.saved, Math.min(receipt.revision, latest.revision)) }, "saving");
        this.wait = 0;
      }
      this.publish({ ...this.snapshot, status: "saved" });
      return true;
    } catch (error) {
      this.publish({ ...this.snapshot, status: "waiting" });
      if (!this.onRefused(error)) {
        this.wait = Math.min(15_000, (this.wait || 1000) * 2);
        this.timer = setTimeout(() => void this.flush(), this.wait);
      }
      return false;
    } finally {
      this.busy = false;
    }
  }

  stop(): void {
    clearTimeout(this.timer);
  }

  private pending(): [string, Entry] | undefined {
    return Object.entries(this.snapshot.entries).find(([, entry]) => entry.revision > entry.saved);
  }

  private put(question: string, entry: Entry, status: Status): void {
    this.publish({ status, entries: { ...this.snapshot.entries, [question]: entry } });
  }

  private publish(next: Snapshot): void {
    this.snapshot = next;
    for (const listener of this.listeners) listener();
  }
}
