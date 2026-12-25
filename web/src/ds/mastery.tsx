import { useTranslation } from "react-i18next";
import type { Schemas } from "@/api/client";
import { cx } from "./cx";

export type MasteryState = Schemas["MasteryView"]["state"];

const FLAME: Record<MasteryState, number> = { unseen: 0, learning: 0.55, weak: 0.38, review: 0.75, mastered: 1 };
const INK: Record<MasteryState, string> = {
  unseen: "text-edge", learning: "text-action-ink", weak: "text-warn", review: "text-action-ink", mastered: "text-accent-ink",
};

/** A lantern whose flame says how well something is known. The flame's size and the rays carry it; colour only agrees. */
export function Lamp({ state, className, label = true }: { state: MasteryState; className?: string; label?: boolean }) {
  const { t } = useTranslation();
  const size = FLAME[state];
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.5"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={cx("size-6", INK[state], className)}
      {...(label ? { role: "img", "aria-label": t(`common.state.${state}`) } : { "aria-hidden": true })}
    >
      <path d="M12 2.2v1.6M8 8.4 12 3.800 16 8.400zM8 8.400h8l-1.500 9.200h-5zM10.200 20h3.600" className="opacity-90" />
      {size > 0 ? (
        <path
          d="M12 9.600c1.900 2 2 3.300 2 4.100a2 2 0 0 1-4 0c0-.8.1-2.100 2-4.100z"
          fill={state === "mastered" ? "var(--glow)" : "currentColor"}
          stroke={state === "mastered" ? "currentColor" : "none"}
          strokeWidth="1"
          style={{ transform: `scale(${size})`, transformOrigin: "12px 15.500px" }}
        />
      ) : null}
      {state === "weak" ? <path d="M6.500 19.500 17.500 6.500" strokeDasharray="1.500 2.600" /> : null}
      {state === "review" ? <path d="M3.500 12a8.500 8.500 0 0 1 2.300-5.800M3.300 6.300l2.600-.3.3 2.600" /> : null}
      {state === "mastered" ? <path d="M4 12H2.500M21.500 12H20M5.700 6.200l-1-1M18.300 6.200l1-1M5.700 17.800l-1 1M18.300 17.800l1 1" /> : null}
    </svg>
  );
}

export function Meter({ value, max = 100, label, tone = "action", className, show }: {
  value: number; max?: number; label: string; tone?: "action" | "accent" | "good" | "warn"; className?: string; show?: string;
}) {
  const share = max ? Math.min(100, Math.max(0, (value / max) * 100)) : 0;
  const fill = { action: "bg-action-ink", accent: "bg-accent", good: "bg-good", warn: "bg-warn" }[tone];
  return (
    <div
      role="meter"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={max}
      aria-valuenow={Math.round(value * 100) / 100}
      aria-valuetext={show}
      className={cx("h-2 overflow-hidden rounded-full bg-sunken shadow-[inset_0_0_0_1px_var(--line)]", className)}
    >
      <div className={cx("h-full rounded-full transition-[inline-size] duration-(--slow)", fill)} style={{ inlineSize: `${share}%` }} />
    </div>
  );
}

/** Five states of a group at once: a single bar, longest first, with the numbers written under it. */
export function Spread({ counts, className }: { counts: Record<MasteryState, number>; className?: string }) {
  const { t } = useTranslation();
  const order: MasteryState[] = ["mastered", "review", "learning", "weak", "unseen"];
  const total = order.reduce((sum, key) => sum + counts[key], 0);
  const tone: Record<MasteryState, string> = {
    mastered: "bg-accent", review: "bg-accent/55", learning: "bg-action-ink", weak: "bg-warn", unseen: "bg-edge/30",
  };
  return (
    <div
      role="img"
      aria-label={order.filter((key) => counts[key]).map((key) => `${t(`common.state.${key}`)}: ${counts[key]}`).join("، ")}
      className={cx("flex h-2.5 gap-0.5 overflow-hidden rounded-full", className)}
    >
      {order.map((key) => (counts[key] ? <span key={key} className={tone[key]} style={{ inlineSize: `${(counts[key] / total) * 100}%` }} /> : null))}
    </div>
  );
}

export function Ring({ share, size = 72, stroke = 7, children, label }: { share: number; size?: number; stroke?: number; children?: React.ReactNode; label: string }) {
  const radius = (size - stroke) / 2;
  const around = 2 * Math.PI * radius;
  return (
    <div role="img" aria-label={label} className="relative grid shrink-0 place-items-center" style={{ inlineSize: size, blockSize: size }}>
      <svg viewBox={`0 0 ${size} ${size}`} className="absolute inset-0 -rotate-90" aria-hidden>
        <circle cx={size / 2} cy={size / 2} r={radius} fill="none" stroke="var(--sunken)" strokeWidth={stroke} />
        <circle
          cx={size / 2} cy={size / 2} r={radius} fill="none" stroke="var(--accent)" strokeWidth={stroke} strokeLinecap="round"
          strokeDasharray={around} strokeDashoffset={around * (1 - Math.min(1, Math.max(0, share)))}
          className="transition-[stroke-dashoffset] duration-(--slow)"
        />
      </svg>
      <span className="relative">{children}</span>
    </div>
  );
}
