import { useTranslation } from "react-i18next";
import { useTitle } from "@/i18n/format";
import type { Schemas } from "./client";

/** The sentence for a recommendation, named after the concept or subject it is about. */
export function useAdvice(): (item: Pick<Schemas["Recommendation"], "kind" | "title">) => string {
  const { t } = useTranslation();
  const title = useTitle();
  return (item) => t(`reasons.advice.${item.kind}`, { title: title(item.title) });
}
