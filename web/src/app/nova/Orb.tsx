import { useId } from "react";
import { cx } from "@/ds/cx";

export type NovaState = "idle" | "explaining" | "listening" | "thinking" | "success" | "retry" | "error";

/** NOVA: a blown-glass drop with a light inside and a brass ring. The state changes the light and the ring, never a face. */
export function Orb({ state = "idle", className }: { state?: NovaState; className?: string }) {
  const id = useId();
  return (
    <svg viewBox="0 0 72 80" data-state={state} aria-hidden className={cx("nova overflow-visible", className)}>
      <defs>
        <radialGradient id={`${id}g`} cx="38%" cy="30%" r="78%">
          <stop offset="0" stopColor="#fff" stopOpacity=".92" />
          <stop offset=".3" stopColor="var(--glow)" stopOpacity=".5" />
          <stop offset=".72" stopColor="var(--source-3)" stopOpacity=".42" />
          <stop offset="1" stopColor="var(--chrome)" stopOpacity=".72" />
        </radialGradient>
        <radialGradient id={`${id}l`}>
          <stop offset="0" stopColor="#fff" />
          <stop offset=".34" stopColor="var(--glow)" />
          <stop offset="1" stopColor="var(--glow)" stopOpacity="0" />
        </radialGradient>
        <linearGradient id={`${id}b`} x1="0" x2="1">
          <stop offset="0" stopColor="var(--accent)" />
          <stop offset=".45" stopColor="#fff" stopOpacity=".95" />
          <stop offset="1" stopColor="var(--accent)" />
        </linearGradient>
        <radialGradient id={`${id}h`}>
          <stop offset="0" stopColor="var(--glow)" stopOpacity=".55" />
          <stop offset="1" stopColor="var(--glow)" stopOpacity="0" />
        </radialGradient>
      </defs>
      <circle className="nova-halo" cx="36" cy="45" r="35" fill={`url(#${id}h)`} />
      <g className="nova-wave" fill="none" stroke="var(--accent)" strokeWidth="1.200">
        <circle cx="36" cy="45" r="27" />
        <circle cx="36" cy="45" r="27" />
      </g>
      <g className="nova-ring" fill="none" strokeWidth="2.400" strokeLinecap="round" stroke={`url(#${id}b)`}>
        <path d="M7.500 50a28.500 7.500 0 0 1 57 0" opacity=".55" />
      </g>
      <g className="nova-body">
        <path d="M36 10c7.500 12 19 19.500 19 34a19 19 0 0 1-38 0c0-14.500 11.500-22 19-34z" fill={`url(#${id}g)`} stroke="#fff" strokeOpacity=".6" strokeWidth=".8" />
        <circle className="nova-light" cx="36" cy="46" r="13" fill={`url(#${id}l)`} />
        <path d="M24 43c.4-7 4.500-11.500 8-16.500" fill="none" stroke="#fff" strokeOpacity=".85" strokeWidth="2.200" strokeLinecap="round" />
        <circle cx="25.500" cy="49.500" r="1.300" fill="#fff" opacity=".8" />
      </g>
      <g className="nova-ring" fill="none" strokeWidth="2.400" strokeLinecap="round" stroke={`url(#${id}b)`}>
        <path d="M7.500 50a28.500 7.500 0 0 0 57 0" />
      </g>
      <circle cx="36" cy="9" r="2.600" fill="var(--accent)" />
      <path className="nova-star" d="m36 0 1.700 5.300L43 7l-5.300 1.700L36 14l-1.700-5.300L29 7l5.300-1.700z" fill="var(--glow)" />
    </svg>
  );
}
