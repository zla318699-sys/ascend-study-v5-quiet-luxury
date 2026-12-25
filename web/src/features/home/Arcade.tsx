import { useTranslation } from "react-i18next";
import type { Schemas } from "@/api/client";
import { useLook, useMode } from "@/app/appearance";
import { Go } from "@/ds/button";
import { cx } from "@/ds/cx";
import { useFormat, useTitle } from "@/i18n/format";

type Progress = Schemas["SubjectProgress"];

/** What the picture says, for people who listen instead of look. */
export const STAGES = ["closed", "open", "lamp", "bright", "full"] as const;

export const nicheArt = (palette: string, mode: string, code: string, stage: number) => `/art/v1/world/${palette}-${mode}/${code}-${stage}.avif`;

/** One bay of the arcade. The picture is chosen by what has been proven, never by time spent. */
export function Niche({ code, stage, className, name }: { code: string; stage: number; className?: string; name?: string }) {
  const { palette } = useLook();
  const mode = useMode();
  return (
    <img
      src={nicheArt(palette, mode, code, stage)}
      alt=""
      width={504}
      height={840}
      decoding="async"
      draggable={false}
      className={className}
      {...(name && { style: { viewTransitionName: name } })}
    />
  );
}

/** The seven subjects as one colonnade: side by side on a wide screen, a walk along it on a phone. */
export function Arcade({ world }: { world: Progress[] }) {
  const { t } = useTranslation();
  const title = useTitle();
  const format = useFormat();
  return (
    <nav aria-label={t("home.world")} className="arcade">
      <ul className="arcade-row">
        {world.map((item, index) => (
          <li key={item.subject_id} className="arcade-bay">
            <Go
              to={`/universe/${item.subject_id}`}
              aria-label={t("home.plaque", { title: title(item.title), stage: t(`home.stage.${STAGES[item.stage] ?? "closed"}`), mastered: item.mastered, total: item.total })}
              className="group absolute inset-0 block rounded-t-full no-underline"
            >
              <Niche code={item.code} stage={item.stage} className={cx("arcade-tile", index > 0 && "arcade-join")} />
              {item.stage >= 2 ? <span aria-hidden className="flame" style={{ animationDelay: `${(index * -1.37) % 4}s`, opacity: 0.25 + item.stage * 0.16 }} /> : null}
              <span aria-hidden className="glass absolute inset-x-[7%] bottom-[2.5%] flex min-h-[15.5%] flex-col justify-center rounded-control px-2 py-1 text-center text-text transition-transform duration-(--normal) group-hover:-translate-y-1 group-focus-visible:-translate-y-1">
                <span className="block text-sm leading-snug font-semibold lg:text-[clamp(0.72rem,0.95vw,0.95rem)]">{title(item.title)}</span>
                <span className="num text-xs text-muted">{format.text(t("common.of", { done: item.mastered, total: item.total }))}</span>
              </span>
            </Go>
          </li>
        ))}
      </ul>
    </nav>
  );
}
