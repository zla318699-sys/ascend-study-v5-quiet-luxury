import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Schemas } from "@/api/client";
import { meant, Saver } from "./saver";

const item = (id: string) => ({ question: { id }, answer: null, confidence: null, flagged: false, revision: 0 }) as unknown as Schemas["ExamItem"];
const receipt = (question_id: string, revision: number) => ({ question_id, revision, saved_at: "2026-01-01T00:00:00Z", remaining_seconds: 100 });
const text = (value: string) => ({ kind: "short" as const, text: value });

beforeEach(() => void vi.useFakeTimers());
afterEach(() => void vi.useRealTimers());

describe("Saver", () => {
  it("waits for a pause in typing, then sends only the latest text", async () => {
    const send = vi.fn((id: string, body: Schemas["ExamAnswerSave"]) => Promise.resolve(receipt(id, body.revision)));
    const saver = new Saver([item("q")], send, () => false);
    saver.change("q", { answer: text("a") });
    saver.change("q", { answer: text("ab") });
    saver.change("q", { answer: text("abc") });
    expect(saver.read().status).toBe("saving");
    await vi.advanceTimersByTimeAsync(700);
    expect(send).toHaveBeenCalledTimes(1);
    expect(send).toHaveBeenCalledWith("q", expect.objectContaining({ answer: text("abc"), revision: 3 }));
    expect(saver.read().status).toBe("saved");
  });

  it("does not call an answer saved until the server confirms it, and retries after a lost connection", async () => {
    let online = false;
    const send = vi.fn((id: string, body: Schemas["ExamAnswerSave"]) => (online ? Promise.resolve(receipt(id, body.revision)) : Promise.reject(new Error("offline"))));
    const saver = new Saver([item("q")], send, () => false);
    saver.change("q", { answer: text("kept") });
    await vi.advanceTimersByTimeAsync(700);
    expect(saver.read().status).toBe("waiting");
    expect(saver.read().entries.q?.saved).toBe(0);
    online = true;
    await vi.advanceTimersByTimeAsync(2000);
    expect(saver.read().status).toBe("saved");
    expect(saver.read().entries.q?.saved).toBe(1);
  });

  it("sends again what changed while a save was on its way", async () => {
    const waiting: (() => void)[] = [];
    const send = vi.fn((id: string, body: Schemas["ExamAnswerSave"]) => new Promise<ReturnType<typeof receipt>>((resolve) => waiting.push(() => resolve(receipt(id, body.revision)))));
    const saver = new Saver([item("q")], send, () => false);
    saver.change("q", { answer: text("first") });
    await vi.advanceTimersByTimeAsync(700);
    saver.change("q", { answer: text("second") });
    waiting.shift()?.();
    await vi.advanceTimersByTimeAsync(0);
    expect(send).toHaveBeenLastCalledWith("q", expect.objectContaining({ answer: text("second"), revision: 2 }));
    waiting.shift()?.();
    await vi.advanceTimersByTimeAsync(0);
    expect(saver.read().status).toBe("saved");
  });

  it("stops trying once the server says the exam is closed", async () => {
    const send = vi.fn(() => Promise.reject(new Error("closed")));
    const saver = new Saver([item("q")], send, () => true);
    saver.change("q", { flagged: true });
    await vi.advanceTimersByTimeAsync(60_000);
    expect(send).toHaveBeenCalledTimes(1);
  });
});

describe("meant", () => {
  it.each([
    [{ kind: "mcq" as const, option_ids: [] }],
    [{ kind: "cloze" as const, blanks: { a: " " } }],
    [{ kind: "matching" as const, pairs: {} }],
    [text("  ")],
  ])("stores %j as a blank", (answer) => expect(meant(answer)).toBeNull());

  it("keeps a partly filled answer", () => {
    const answer = { kind: "cloze" as const, blanks: { a: "MAC", b: "" } };
    expect(meant(answer)).toBe(answer);
  });
});
