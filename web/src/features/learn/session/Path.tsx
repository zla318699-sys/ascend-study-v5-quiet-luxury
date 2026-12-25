import { useTranslation } from "react-i18next";
import { cx } from "@/ds/cx";
import { PHASES, phaseOf, type Step } from "./data";

/** Six small arches on one cord. An arch lights when its phase is behind you. */
export function Path({ step }: { step: Step }) {
  const { t } = useTranslation();
  const at = phaseOf(step);
  const over = step === "done";
  return (
    <nav aria-label={t("session.path")}>
      <ol className="flex gap-1.5 lg:flex-col lg:gap-0">
        {PHASES.map((phase, index) => {
          const state = over || index < at ? "past" : index === at ? "now" : "next";
          return (
            <li key={phase.key} aria-current={state === "now" ? "step" : undefined} className="relative flex-1 lg:flex lg:items-center lg:gap-4 lg:pb-7 lg:last:pb-0">
              {index < PHASES.length - 1 ? (
                <span aria-hidden className={cx("absolute start-[0.95rem] top-10 bottom-0 hidden w-0.5 lg:block", state === "past" ? "bg-accent" : "bg-line")} />
              ) : null}
              <span aria-hidden className={cx("hidden h-10 w-8 rounded-t-full rounded-b-xs border-2 lg:block", state === "past" ? "lit border-accent bg-accent" : state === "now" ? "border-accent bg-accent-soft" : "border-edge/45 bg-surface")} />
              <span aria-hidden className={cx("block h-1.5 rounded-full lg:hidden", state === "past" ? "bg-accent" : state === "now" ? "bg-accent/55" : "bg-line")} />
              <span className={cx("sr-only lg:not-sr-only", state === "now" ? "font-semibold" : "text-sm text-muted")}>{t(`session.phase.${phase.key}`)}</span>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
