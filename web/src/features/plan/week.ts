import type { Schemas } from "@/api/client";
import { parseDay, toDay } from "@/i18n/format";

export type Span = Schemas["AvailabilitySpan"];
/** Monday is 0, as the server counts. The week is shown from Saturday, as people here live it. */
export const WEEK = [5, 6, 0, 1, 2, 3, 4] as const;
export type Weekday = (typeof WEEK)[number];

export const weekdayOf = (day: string): Weekday => ((parseDay(day).getDay() + 6) % 7) as Weekday;

export function addDays(day: string, count: number): string {
  const date = parseDay(day);
  date.setDate(date.getDate() + count);
  return toDay(date);
}

/** Six whole weeks that contain the month of `day`, beginning on a Saturday. */
export function monthGrid(day: string): string[] {
  const first = `${day.slice(0, 8)}01`;
  const start = addDays(first, -WEEK.indexOf(weekdayOf(first)));
  return Array.from({ length: 42 }, (_, index) => addDays(start, index));
}

export function addMonths(day: string, count: number): string {
  const date = parseDay(`${day.slice(0, 8)}01`);
  date.setMonth(date.getMonth() + count);
  return toDay(date);
}

export const toClock = (minutes: number): string => `${String(Math.floor(minutes / 60) % 24).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;
export const fromClock = (text: string): number => {
  const [hours = 0, minutes = 0] = text.split(":").map(Number);
  return hours * 60 + minutes;
};

export interface Draft { kind: Span["kind"]; energy: NonNullable<Span["energy"]>; days: readonly Weekday[]; from: number; to: number }

/** One entry becomes spans that stay inside their day: a night is cut at midnight and continues on the next day. */
export function toSpans({ kind, energy, days, from, to }: Draft): Span[] {
  const end = to === 0 ? 1440 : to;
  return days.flatMap((weekday): Span[] =>
    end > from
      ? [{ weekday, kind, energy, start_minute: from, end_minute: end }]
      : [
          { weekday, kind, energy, start_minute: from, end_minute: 1440 },
          { weekday: (weekday + 1) % 7, kind, energy, start_minute: 0, end_minute: end },
        ],
  );
}

/** The first day on which two spans of the same kind would overlap. */
export function clash(spans: readonly Span[]): Weekday | null {
  for (const [index, a] of spans.entries())
    for (const b of spans.slice(index + 1))
      if (a.weekday === b.weekday && a.kind === b.kind && a.start_minute < b.end_minute && b.start_minute < a.end_minute) return a.weekday as Weekday;
  return null;
}
