import { useTranslation } from "react-i18next";
import type { Schemas } from "@/api/client";
import { useTitle } from "@/i18n/format";

/** The next action in words. It never appears without a destination: see `nextPath`. */
export function NextTitle({ next }: { next: Schemas["NextAction"] }) {
  const { t } = useTranslation();
  const title = useTitle()(next.title);
  if (next.kind === "running_exam" && title) return t("home.next.running_exam_named", { title });
  return t(`home.next.${next.kind}`, { title });
}
