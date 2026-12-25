import { useEffect, useRef, useState, type ReactNode } from "react";
import { cx } from "@/ds/cx";
import { Mixed } from "@/ds/mixed";

export interface Wire {
  from: string;
  to: string;
  label?: string | null;
  tone?: "now" | "seen" | "later";
  /** A relation without a direction: dashed, and with no arrowhead. */
  plain?: boolean;
}

interface Drawn extends Wire {
  path: string;
  x: number;
  y: number;
}

/**
 * Lays an SVG under ordinary HTML boxes and joins those marked `data-part`. The boxes decide the layout, in either
 * reading direction and at any width; the wires only follow them.
 */
export function Wired({ wires, className, children }: { wires: Wire[]; className?: string; children: ReactNode }) {
  const box = useRef<HTMLDivElement>(null);
  const [drawn, setDrawn] = useState<Drawn[]>([]);
  const key = JSON.stringify(wires);
  useEffect(() => {
    const root = box.current;
    if (!root) return;
    const draw = () => {
      const frame = root.getBoundingClientRect();
      const find = (id: string) => root.querySelector(`[data-part="${CSS.escape(id)}"]`)?.getBoundingClientRect();
      setDrawn(
        (JSON.parse(key) as Wire[]).flatMap((wire) => {
          const a = find(wire.from);
          const b = find(wire.to);
          return a && b ? [{ ...wire, ...route(a, b, frame, wire.plain) }] : [];
        }),
      );
    };
    const observer = new ResizeObserver(draw);
    observer.observe(root);
    for (const part of root.querySelectorAll("[data-part]")) observer.observe(part);
    return () => observer.disconnect();
  }, [key]);
  return (
    <div ref={box} className={cx("relative isolate", className)}>
      <svg aria-hidden className="pointer-events-none absolute inset-0 -z-10 size-full overflow-visible">
        {drawn.map((wire) => {
          const tone = wire.tone === "now" ? "var(--accent)" : wire.tone === "later" ? "var(--line)" : "var(--edge)";
          return (
            <g key={`${wire.from}-${wire.to}`} fill="none" stroke={tone} strokeWidth={wire.tone === "now" ? 2.5 : 1.5} strokeLinecap="round" strokeLinejoin="round">
              <path d={wire.path} strokeDasharray={wire.plain ? "2 5" : undefined} className={wire.tone === "now" && !wire.plain ? "wire-now" : undefined} />
            </g>
          );
        })}
      </svg>
      {children}
      {drawn.map((wire) =>
        wire.label ? (
          <span
            key={`${wire.from}-${wire.to}`}
            aria-hidden
            className="pointer-events-none absolute -translate-x-1/2 -translate-y-1/2 rounded-full border border-line bg-surface px-2 text-xs whitespace-nowrap text-muted"
            style={{ left: wire.x, top: wire.y }}
          >
            <Mixed>{wire.label}</Mixed>
          </span>
        ) : null,
      )}
    </div>
  );
}

function route(a: DOMRect, b: DOMRect, frame: DOMRect, plain = false): Pick<Drawn, "path" | "x" | "y"> {
  const ax = (a.left + a.right) / 2 - frame.left;
  const ay = (a.top + a.bottom) / 2 - frame.top;
  const bx = (b.left + b.right) / 2 - frame.left;
  const by = (b.top + b.bottom) / 2 - frame.top;
  const gapX = Math.max(a.left, b.left) - Math.min(a.right, b.right);
  const gapY = Math.max(a.top, b.top) - Math.min(a.bottom, b.bottom);
  const across = gapX >= gapY;
  const side = across ? Math.sign(bx - ax) || 1 : 0;
  const down = across ? 0 : Math.sign(by - ay) || 1;
  const start = { x: ax + (side * a.width) / 2, y: ay + (down * a.height) / 2 };
  const end = { x: bx - (side * b.width) / 2, y: by - (down * b.height) / 2 };
  const bend = across ? Math.abs(end.x - start.x) / 2 : Math.abs(end.y - start.y) / 2;
  const tip = 6;
  const last = { x: end.x - side * tip, y: end.y - down * tip };
  const head = across
    ? `M${end.x - side * 8} ${end.y - 5}L${end.x - side * 1.5} ${end.y}l${-side * 6.5} 5`
    : `M${end.x - 5} ${end.y - down * 8}L${end.x} ${end.y - down * 1.5}l5 ${-down * 6.5}`;
  return {
    path: `M${start.x} ${start.y}C${start.x + side * bend} ${start.y + down * bend} ${last.x - side * bend} ${last.y - down * bend} ${last.x + side * 3} ${last.y + down * 3}${plain ? "" : head}`,
    x: (start.x + end.x) / 2,
    y: (start.y + end.y) / 2,
  };
}
