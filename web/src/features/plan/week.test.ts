import { describe, expect, it } from "vitest";
import { addDays, addMonths, clash, fromClock, monthGrid, toClock, toSpans, weekdayOf, type Span } from "./week";

describe("days", () => {
  it("counts from Monday, like the server", () => {
    expect(weekdayOf("2026-12-21")).toBe(0);
    expect(weekdayOf("2026-12-25")).toBe(4);
  });
  it("crosses months and leap days", () => {
    expect(addDays("2027-12-31", 1)).toBe("2028-01-01");
    expect(addDays("2028-02-28", 1)).toBe("2028-02-29");
    expect(addMonths("2026-12-25", 1)).toBe("2027-01-01");
  });
  it("draws whole weeks from Saturday around the month", () => {
    const grid = monthGrid("2026-12-25");
    expect(grid).toHaveLength(42);
    expect(weekdayOf(grid[0] ?? "")).toBe(5);
    expect(grid).toContain("2026-12-01");
    expect(grid).toContain("2026-12-31");
  });
  it("reads and writes clock times", () => {
    expect(fromClock("22:35")).toBe(1355);
    expect(toClock(1355)).toBe("22:35");
    expect(toClock(1440)).toBe("00:00");
  });
});

describe("spans", () => {
  const draft = { kind: "sleep" as const, energy: "medium" as const };
  it("cuts a night at midnight and carries it into the next day, also over the week's end", () => {
    expect(toSpans({ ...draft, days: [6], from: 23 * 60, to: 7 * 60 })).toEqual([
      { ...draft, weekday: 6, start_minute: 1380, end_minute: 1440 },
      { ...draft, weekday: 0, start_minute: 0, end_minute: 420 },
    ]);
  });
  it("keeps a span that ends at midnight in one piece", () => {
    expect(toSpans({ ...draft, days: [1], from: 1200, to: 0 })).toEqual([{ ...draft, weekday: 1, start_minute: 1200, end_minute: 1440 }]);
  });
  it("finds an overlap only within one kind and one day", () => {
    const span = (weekday: number, kind: Span["kind"], start_minute: number, end_minute: number): Span => ({ weekday, kind, start_minute, end_minute, energy: "medium" });
    expect(clash([span(1, "study", 60, 120), span(1, "work", 60, 120), span(2, "study", 60, 120)])).toBeNull();
    expect(clash([span(1, "study", 60, 120), span(1, "study", 120, 180)])).toBeNull();
    expect(clash([span(1, "study", 60, 120), span(1, "study", 119, 180)])).toBe(1);
  });
});
