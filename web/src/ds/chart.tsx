import { useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { cx } from "./cx";

export interface Bar {
  key: string;
  label: string;
  /** Said in full in the tooltip and the table. */
  name?: string;
  value: number;
  shown: string;
  detail?: string;
  strong?: boolean;
}

/** Vertical bars for one measure over time. Built from boxes, so the first day sits where the language starts. */
export function Bars({ bars, title, unit, height = 132, every = 1, empty }: {
  bars: Bar[]; title: string; unit: string; height?: number; /** Name one bar in this many along the axis. */ every?: number; empty?: ReactNode;
}) {
  const [at, setAt] = useState<string | null>(null);
  const top = Math.max(1, ...bars.map((bar) => bar.value));
  const peak = bars.find((bar) => bar.value === top && bar.value > 0);
  if (!peak && empty) return empty;
  return (
    <figure className="pt-6">
      <div aria-hidden className="relative flex items-end gap-0.5" style={{ blockSize: height }} onPointerLeave={() => setAt(null)}>
        <span className="absolute inset-x-0 top-0 border-t border-line" />
        <span className="absolute inset-x-0 top-1/2 border-t border-line" />
        <span className="absolute inset-x-0 bottom-0 border-t border-edge/50" />
        {bars.map((bar) => {
          const open = at === bar.key;
          return (
            <div key={bar.key} className="relative flex h-full flex-1 items-end justify-center" onPointerEnter={() => setAt(bar.key)} onPointerDown={() => setAt(bar.key)}>
              <div
                className={cx("w-full max-w-6 rounded-t-[4px] transition-[block-size,opacity] duration-(--slow)", at && !open && "opacity-55", bar.strong === false ? "bg-chart-1/45" : "bg-chart-1")}
                style={{ blockSize: bar.value ? `max(3px, ${(bar.value / top) * 100}%)` : 0 }}
              />
              {bar === peak && !at ? (
                <span className="num absolute mb-1 text-xs font-semibold text-text" style={{ insetBlockEnd: "100%" }}>{bar.shown}</span>
              ) : null}
              {open ? (
                <div className="absolute bottom-[calc(100%+0.25rem)] z-10 w-max max-w-44 rounded-control border border-line bg-raised px-3 py-1.5 text-xs shadow-lift">
                  <span className="block font-semibold">{bar.shown} {unit}</span>
                  <span className="block text-muted">{bar.name ?? bar.label}</span>
                  {bar.detail ? <span className="block text-muted">{bar.detail}</span> : null}
                </div>
              ) : null}
            </div>
          );
        })}
      </div>
      <div aria-hidden className="mt-1.5 flex gap-0.5 text-xs text-muted">
        {bars.map((bar, index) => (
          <span key={bar.key} className={cx("flex-1 text-center whitespace-nowrap", every === 1 ? "truncate" : "w-0 overflow-visible", bar.strong && "font-semibold text-text")}>{index % every ? "" : bar.label}</span>
        ))}
      </div>
      <AsTable title={title} unit={unit} bars={bars} />
    </figure>
  );
}

/** Horizontal bars for comparing a few named things. The number sits beside its bar, never inside it. */
export function Rows({ bars, title, unit, max, tone = "bg-chart-1" }: { bars: Bar[]; title: string; unit: string; max?: number; tone?: string }) {
  const top = max ?? Math.max(1, ...bars.map((bar) => bar.value));
  return (
    <figure>
      <dl aria-label={title} className="grid gap-3">
        {bars.map((bar) => (
          <div key={bar.key} title={bar.detail}>
            <div className="flex items-baseline justify-between gap-4 text-sm">
              <dt className="min-w-0 truncate">{bar.label}</dt>
              <dd className="num font-semibold">{bar.shown}<span className="sr-only"> {unit}</span></dd>
            </div>
            <div aria-hidden className="mt-1 h-2 rounded-e-[4px] bg-sunken">
              <div className={cx("h-full rounded-e-[4px] transition-[inline-size] duration-(--slow)", tone)} style={{ inlineSize: `${(bar.value / top) * 100}%` }} />
            </div>
            {bar.detail ? <p className="mt-0.5 text-xs text-muted">{bar.detail}</p> : null}
          </div>
        ))}
      </dl>
    </figure>
  );
}

/** An estimate is a range, so it is drawn as one: no single number pretends to be the answer. */
export function RangeBar({ low, high, label }: { low: number; high: number; label: string }) {
  return (
    <div role="img" aria-label={label} className="relative h-3 rounded-full bg-sunken shadow-[inset_0_0_0_1px_var(--line)]">
      {[25, 50, 75].map((mark) => <span key={mark} aria-hidden className="absolute inset-y-0 w-px bg-line" style={{ insetInlineStart: `${mark}%` }} />)}
      <div className="absolute inset-y-0 min-w-2 rounded-full bg-chart-1" style={{ insetInlineStart: `${low}%`, inlineSize: `${Math.max(2, high - low)}%` }} />
    </div>
  );
}

function AsTable({ title, unit, bars }: { title: string; unit: string; bars: Bar[] }) {
  const { t } = useTranslation();
  return (
    <details className="mt-2 text-sm">
      <summary className="tap inline-flex list-none items-center text-xs font-semibold text-muted hover:text-text [&::-webkit-details-marker]:hidden">{t("home.asTable")}</summary>
      <table className="w-full text-start">
        <caption className="sr-only">{title}</caption>
        <thead className="sr-only"><tr><th scope="col">{t("home.when")}</th><th scope="col">{unit}</th></tr></thead>
        <tbody>
          {bars.map((bar) => (
            <tr key={bar.key} className="border-t border-line">
              <th scope="row" className="py-1 text-start font-normal text-muted">{bar.name ?? bar.label}</th>
              <td className="num py-1 text-end">{bar.shown}{bar.detail ? <span className="text-muted">، {bar.detail}</span> : null}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </details>
  );
}
