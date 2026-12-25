import { cx } from "@/ds/cx";
import type { MasteryState } from "@/ds/mastery";

const SHAPE = "M12 1.500 14.300 8.100 20.600 5.200 17.100 11.200 22.700 14.900 16 15.600 15.700 22.300 12 16.700 8.300 22.300 8 15.600 1.300 14.900 6.900 11.200 3.400 5.200 9.700 8.100z";
const FILL: Record<MasteryState, { fill: string; ring: string; size: number }> = {
  unseen: { fill: "transparent", ring: "var(--chrome-muted)", size: 0.72 },
  learning: { fill: "color-mix(in srgb, var(--glow) 45%, transparent)", ring: "var(--glow)", size: 0.84 },
  weak: { fill: "transparent", ring: "var(--glow)", size: 0.84 },
  review: { fill: "color-mix(in srgb, var(--glow) 72%, transparent)", ring: "var(--glow)", size: 0.92 },
  mastered: { fill: "var(--glow)", ring: "var(--glow)", size: 1 },
};

/** Brightness is mastery. Shape carries it too: empty, half, dashed, ringed and rayed. */
export function Star({ state, className }: { state: MasteryState; className?: string }) {
  const look = FILL[state];
  return (
    <svg viewBox="-6 -6 36 36" aria-hidden className={cx("size-12 overflow-visible", className)}>
      {state === "mastered" ? <circle cx="12" cy="12.500" r="16" fill="url(#star-halo)" /> : null}
      <g transform={`translate(12 12.500) scale(${look.size}) translate(-12 -12.500)`}>
        <path d={SHAPE} fill={look.fill} stroke={look.ring} strokeWidth="1.300" strokeLinejoin="round" strokeDasharray={state === "weak" ? "2 2.200" : undefined} />
      </g>
      {state === "review" ? <circle cx="12" cy="12.500" r="14" fill="none" stroke="var(--glow)" strokeWidth=".9" strokeDasharray="1.500 3" /> : null}
    </svg>
  );
}

export function StarDefs() {
  return (
    <svg aria-hidden className="absolute size-0">
      <defs>
        <radialGradient id="star-halo">
          <stop offset="0" stopColor="var(--glow)" stopOpacity=".75" />
          <stop offset="1" stopColor="var(--glow)" stopOpacity="0" />
        </radialGradient>
      </defs>
    </svg>
  );
}
