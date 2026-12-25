import { useTranslation } from "react-i18next";
import { useLook } from "@/app/appearance";
import { digits } from "./digits";

const DAY = 86_400_000;

/** A calendar date from the server ("2026-12-23") is a day, not an instant: never let a time zone move it. */
export function parseDay(value: string): Date {
  const [year = 0, month = 1, day = 1] = value.slice(0, 10).split("-").map(Number);
  return new Date(year, month - 1, day);
}

export function toDay(value: Date): string {
  const pad = (part: number) => String(part).padStart(2, "0");
  return `${value.getFullYear()}-${pad(value.getMonth() + 1)}-${pad(value.getDate())}`;
}

export function daysBetween(from: string, to: string): number {
  return Math.round((parseDay(to).getTime() - parseDay(from).getTime()) / DAY);
}

export interface Format {
  number(value: number, options?: Intl.NumberFormatOptions): string;
  percent(value: number): string;
  /** A share between 0 and 1. */
  share(value: number): string;
  date(value: string | Date, options?: Intl.DateTimeFormatOptions): string;
  day(value: string | Date): string;
  weekday(value: string | Date): string;
  time(value: string | Date): string;
  /** Minutes after midnight, as shown on a clock. */
  clock(minutes: number): string;
  duration(minutes: number): string;
  /** "Today", "tomorrow", "3 days ago". */
  relative(value: string, today?: string): string;
  text(value: string): string;
}

export function useFormat(): Format {
  const { t, i18n } = useTranslation();
  const { digits: wanted } = useLook();
  const tag = `${i18n.language === "en" ? "en-GB" : "ar-EG"}-u-nu-latn`;
  const shown = (value: string) => (wanted === "arabic" ? digits.apply(value) : value);
  const asDate = (value: string | Date) =>
    typeof value === "string" ? (value.length === 10 ? parseDay(value) : new Date(value)) : value;
  const number: Format["number"] = (value, options) => shown(new Intl.NumberFormat(tag, options).format(value));
  const date: Format["date"] = (value, options) =>
    shown(new Intl.DateTimeFormat(tag, options ?? { day: "numeric", month: "long", year: "numeric" }).format(asDate(value)));
  return {
    number,
    percent: (value) => shown(`${Math.round(value)}%`),
    share: (value) => shown(`${Math.round(value * 100)}%`),
    date,
    day: (value) => date(value, { weekday: "long", day: "numeric", month: "long" }),
    weekday: (value) => date(value, { weekday: "long" }),
    time: (value) => date(value, { hour: "numeric", minute: "2-digit" }),
    clock: (minutes) => {
      const at = new Date(2026, 0, 1, Math.floor(minutes / 60) % 24, minutes % 60);
      return date(at, { hour: "numeric", minute: "2-digit" });
    },
    duration: (minutes) => {
      const hours = Math.floor(minutes / 60);
      const rest = Math.round(minutes % 60);
      if (!hours) return t("common.unit.minutes", { count: rest });
      const whole = t("common.unit.hours", { count: hours });
      return rest ? `${whole} ${t("common.and")}${i18n.language === "en" ? " " : ""}${t("common.unit.minutes", { count: rest })}` : whole;
    },
    relative: (value, today = toDay(new Date())) => {
      const distance = daysBetween(today, value.length === 10 ? value : toDay(new Date(value)));
      if (distance === 0) return t("common.when.today");
      if (distance === 1) return t("common.when.tomorrow");
      if (distance === -1) return t("common.when.yesterday");
      if (Math.abs(distance) > 21) return date(value, { day: "numeric", month: "long" });
      const days = t("common.unit.days", { count: Math.abs(distance) });
      return distance > 0 ? t("common.when.inDays", { days }) : t("common.when.ago", { days });
    },
    text: shown,
  };
}

/** Bilingual names come from the server; the learner's language decides which one leads. */
export function useTitle(): (title: { ar: string; en: string } | null | undefined) => string {
  const { i18n } = useTranslation();
  return (title) => (title ? (i18n.language === "en" ? title.en || title.ar : title.ar || title.en) : "");
}
