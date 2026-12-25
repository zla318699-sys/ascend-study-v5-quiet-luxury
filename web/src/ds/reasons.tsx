import { ChevronDown } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { Schemas } from "@/api/client";
import { useReason } from "@/api/reasons";
import { Mixed } from "./mixed";
import { cx } from "./cx";

/** Every suggestion can be opened to see what it rests on. */
export function Reasons({ reasons, note, open, className }: { reasons: Schemas["Reason"][]; note?: string; open?: boolean; className?: string }) {
  const { t } = useTranslation();
  const say = useReason();
  if (!reasons.length) return null;
  const list = (
    <ul className="grid gap-1 text-sm text-muted">
      {reasons.map((reason, index) => (
        <li key={index} className="flex gap-2 before:mt-[0.75em] before:size-1.5 before:shrink-0 before:rounded-full before:bg-accent">
          <span><Mixed>{say(reason)}</Mixed></span>
        </li>
      ))}
      {note ? <li className="ps-3.5 text-xs">{note}</li> : null}
    </ul>
  );
  if (open) return <div className={className}>{list}</div>;
  return (
    <details className={cx("group", className)}>
      <summary className="tap inline-flex list-none items-center gap-1.5 rounded-xs text-sm font-semibold text-action-ink [&::-webkit-details-marker]:hidden">
        {t("common.why")}
        <ChevronDown aria-hidden className="size-4 transition-transform duration-(--normal) group-open:rotate-180" />
      </summary>
      <div className="pb-1">{list}</div>
    </details>
  );
}
