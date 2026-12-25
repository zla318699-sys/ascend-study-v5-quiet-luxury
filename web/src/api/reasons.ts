import { useTranslation } from "react-i18next";
import { useFormat } from "@/i18n/format";
import type { Words } from "@/i18n";
import type { Schemas } from "./client";

type Reason = Schemas["Reason"];
type Tag = keyof Words["reasons"]["tag"];

/** The server sends a code and the learner's own numbers; the sentence is written here, in either language. */
export function useReason(): (reason: Reason) => string {
  const { t } = useTranslation();
  const format = useFormat();
  const tag = (kind: "confusion" | "misconception", value: unknown) =>
    t(`reasons.tag.${`${kind}:${String(value)}` as Tag}`, { defaultValue: t("reasons.tag.other") });
  return ({ code, params = {} }) => {
    const count = (name: string) => Number(params[name] ?? 0);
    const shown = {
      days: t("common.unit.days", { count: count("days") }),
      seconds: t("common.unit.seconds", { count: count("seconds") }),
      times: t("common.unit.times", { count: count("times") }),
      percent: count("percent"),
      low: count("low"),
      high: count("high"),
      recent: count("recent"),
      previous: count("previous"),
      concepts: String(params.concepts ?? ""),
      date: params.date ? format.date(String(params.date), { day: "numeric", month: "long" }) : "",
    };
    if (code === "known_confusion") return t("reasons.why.known_confusion", { idea: tag("confusion", params.pair) });
    if (code === "known_misconception") return t("reasons.why.known_misconception", { idea: tag("misconception", params.idea) });
    if (code === "due_today" && params.count !== undefined)
      return t("reasons.why.due_today_count", { reviews: t("common.unit.reviews", { count: count("count") }) });
    if (code === "exam_soon" && count("days") === 0) return t("reasons.why.exam_soon_today");
    return t(`reasons.why.${code}`, shown);
  };
}
