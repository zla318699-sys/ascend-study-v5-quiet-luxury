import { useTranslation } from "react-i18next";
import type { Schemas } from "@/api/client";
import { useFormat, useTitle } from "@/i18n/format";
import { cx } from "./cx";

type Achievement = Schemas["AchievementView"];

const GLYPH: Record<Achievement["kind"], string> = {
  crystal: "M20 11l6 6-6 12-6-12zM14 17h12M20 11v18",
  badge: "M17 11h6M18 11v6l-5 9a2 2 0 0 0 1.800 3h10.400a2 2 0 0 0 1.800-3l-5-9v-6M15.500 23h9",
  milestone: "M20 11v18M20 13h7l-2 3 2 3h-7M16 29h8",
  record: "M12 27l5-7 4 4 7-11M23 13h5v5",
  collection: "M12 14h16v4H12zM13 18v10h14V18M17 22h6",
  summit: "M10 28l7-13 4 6 2-3 7 10zM17 15v-4l4 1.500-4 1.500",
};

/** A brass seal cut as an eight-point star, the same star that runs along the arcade. */
export function Seal({ kind, className, dim }: { kind: Achievement["kind"]; className?: string; dim?: boolean }) {
  return (
    <svg viewBox="0 0 40 40" aria-hidden className={cx("shrink-0", dim ? "text-edge" : "text-accent", className)}>
      <path d="M20 1.500l5.600 5.300 7.700-.2.200 7.700 5.300 5.700-5.300 5.700-.2 7.700-7.700-.2-5.600 5.300-5.600-5.300-7.700.2-.2-7.700L1.200 20l5.300-5.700.2-7.700 7.700.2z" fill={dim ? "var(--sunken)" : "var(--accent-soft)"} stroke="currentColor" strokeWidth="1.200" strokeLinejoin="round" />
      <circle cx="20" cy="20" r="12.600" fill="none" stroke="currentColor" strokeWidth=".6" strokeDasharray="1 1.600" />
      <path d={GLYPH[kind]} fill="none" stroke={dim ? "currentColor" : "var(--accent-ink)"} strokeWidth="1.500" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

/** Achievements are stored as codes; the sentence says exactly what was proven. */
export function useAchievementTitle(): (item: Pick<Achievement, "code" | "kind" | "title">) => string {
  const { t } = useTranslation();
  const title = useTitle();
  const format = useFormat();
  return ({ code, kind, title: name }) => {
    const parts = code.split(":");
    switch (kind) {
      case "milestone":
        return t("account.achievement.milestone", { count: Number(/\d+$/.exec(code)?.[0] ?? 0) });
      case "record":
        return t("account.achievement.record", { title: title(name), percent: format.number(Number(parts[2] ?? 0)) });
      case "badge": {
        const lab = (parts[1] ?? "").replace(/^lab-/, "");
        return t("account.achievement.badge", { lab: t(`common.lab.${lab as "network"}`) });
      }
      default:
        return t(`account.achievement.${kind}`, { title: title(name) });
    }
  };
}
