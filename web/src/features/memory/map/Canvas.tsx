import { useLayoutEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { useTranslation } from "react-i18next";
import type { Schemas } from "@/api/client";
import { cx } from "@/ds/cx";
import { Lamp, type MasteryState } from "@/ds/mastery";
import { arrange, bounds, type Spot } from "./layout";

type Node = Schemas["MindmapNodeView"];

/**
 * The map itself. It is always laid out left to right underneath, so that a place keeps its meaning when the language
 * changes; every label follows its own direction.
 */
export function Canvas({ nodes, center, states, picked, moving, zoom = 1, onPick, onPlace, className }: {
  nodes: Node[]; center: string; states?: Map<string, MasteryState>; picked?: string | null; moving?: string | null; zoom?: number;
  onPick?: (id: string | null) => void; onPlace?: (id: string, spot: Spot) => void; className?: string;
}) {
  const { t, i18n } = useTranslation();
  const frame = useRef<HTMLDivElement>(null);
  const stage = useRef<HTMLDivElement>(null);
  const drag = useRef<{ id: string; x: number; y: number; from: Spot; moved: boolean } | null>(null);
  const [held, setHeld] = useState<{ id: string; spot: Spot } | null>(null);
  const spots = arrange(nodes, i18n.language === "en" ? "left" : "right");
  if (held) spots.set(held.id, held.spot);
  const box = bounds(spots.values());
  const middle = { x: -box.left * zoom, y: -box.top * zoom };
  const count = nodes.length;
  useLayoutEffect(() => {
    const view = frame.current;
    if (view) view.scrollTo({ left: middle.x - view.clientWidth / 2, top: middle.y - view.clientHeight / 2 });
    // Only when the map is opened, zoomed or grows. Following every drag would pull it from under the finger.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [zoom, count]);
  const at = (event: { clientX: number; clientY: number }): Spot => {
    const rect = stage.current?.getBoundingClientRect();
    return rect ? { x: (event.clientX - rect.left) / zoom + box.left, y: (event.clientY - rect.top) / zoom + box.top } : { x: 0, y: 0 };
  };
  const start = (event: PointerEvent, id: string) => {
    const from = spots.get(id);
    if (!onPlace || !from || event.pointerType === "touch") return;
    event.currentTarget.setPointerCapture(event.pointerId);
    drag.current = { id, x: event.clientX, y: event.clientY, from, moved: false };
  };
  const shift = (event: PointerEvent) => {
    const now = drag.current;
    if (!now) return;
    const [dx, dy] = [(event.clientX - now.x) / zoom, (event.clientY - now.y) / zoom];
    if (!now.moved && Math.hypot(dx, dy) < 5) return;
    now.moved = true;
    setHeld({ id: now.id, spot: { x: now.from.x + dx, y: now.from.y + dy } });
  };
  const stop = () => {
    const now = drag.current;
    drag.current = null;
    if (now?.moved && held) onPlace?.(held.id, held.spot);
    setHeld(null);
    return now?.moved ?? false;
  };
  const nudge = (event: KeyboardEvent, id: string) => {
    const step = { ArrowUp: [0, -20], ArrowDown: [0, 20], ArrowLeft: [-20, 0], ArrowRight: [20, 0] }[event.key];
    const from = spots.get(id);
    if (!step || !from || !onPlace || !event.altKey) return;
    event.preventDefault();
    onPlace(id, { x: from.x + (step[0] ?? 0), y: from.y + (step[1] ?? 0) });
  };
  const name = (id: string | null) => nodes.find((node) => node.id === id)?.label ?? center;
  const curve = (a: Spot, b: Spot) => {
    const bend = (b.x - a.x) / 2;
    return `M${a.x} ${a.y}C${a.x + bend} ${a.y} ${b.x - bend} ${b.y} ${b.x} ${b.y}`;
  };
  const spotOf = (id: string | null): Spot => (id ? spots.get(id) : undefined) ?? { x: 0, y: 0 };
  return (
    <div
      ref={frame} dir="ltr" role="group" aria-label={t("mindmap.title", { title: center })}
      onClick={(event) => {
        if (moving) onPlace?.(moving, at(event));
        else if (!(event.target as HTMLElement).closest("button")) onPick?.(null);
      }}
      className={cx("map-ground relative overflow-auto overscroll-contain rounded-card border border-line", moving && "cursor-crosshair", className)}
    >
      <div className="grid h-max min-h-full w-max min-w-full place-content-center">
      <div style={{ width: box.width * zoom, height: box.height * zoom }} className="relative">
        <div ref={stage} className="absolute top-0 left-0 origin-top-left" style={{ width: box.width, height: box.height, transform: `scale(${zoom})` }}>
          <svg aria-hidden viewBox={`${box.left} ${box.top} ${box.width} ${box.height}`} className="absolute inset-0 size-full" fill="none">
            {nodes.map((node) => (
              <path key={node.id} d={curve(spotOf(node.parent_id), spotOf(node.id))} stroke={picked === node.id ? "var(--accent)" : "var(--edge)"} strokeWidth={node.parent_id ? 1.75 : 3} strokeLinecap="round" opacity={node.parent_id ? 0.7 : 0.9} />
            ))}
          </svg>
          <div className="lit absolute -translate-1/2 rounded-full bg-action px-6 py-3.5 text-center font-semibold text-on-action" style={{ left: -box.left, top: -box.top, maxWidth: 210 }}>{center}</div>
          {nodes.map((node) => {
            const spot = spotOf(node.id);
            const parent = spotOf(node.parent_id);
            const state = node.concept_id ? states?.get(node.concept_id) : undefined;
            return (
              <div key={node.id} className="absolute -translate-1/2" style={{ left: spot.x - box.left, top: spot.y - box.top }}>
                {node.link_label ? (
                  <span dir="auto" className="pointer-events-none absolute top-1/2 left-1/2 max-w-28 truncate rounded-full bg-canvas px-1.5 text-xs text-muted" style={{ transform: `translate(calc(-50% + ${(parent.x - spot.x) * 0.52}px), calc(-50% + ${(parent.y - spot.y) * 0.52}px))` }}>{node.link_label}</span>
                ) : null}
                <button
                  type="button" aria-pressed={picked === node.id} aria-label={t("mindmap.node", { label: node.label, parent: name(node.parent_id) })}
                  disabled={!onPick}
                  onPointerDown={(event) => start(event, node.id)} onPointerMove={shift}
                  onClick={(event) => { if (moving) return; event.stopPropagation(); if (!stop()) onPick?.(node.id); }}
                  onPointerCancel={() => { drag.current = null; setHeld(null); }}
                  onKeyDown={(event) => nudge(event, node.id)}
                  className={cx(
                    "relative flex min-h-11 w-max max-w-48 items-center gap-2 rounded-control border px-3.5 py-2 text-sm leading-snug select-none",
                    node.parent_id ? "bg-raised" : "bg-accent-soft font-semibold",
                    picked === node.id ? "border-action shadow-lift ring-2 ring-action" : "border-edge/45 shadow-rest hover:border-edge",
                    held?.id === node.id && "cursor-grabbing",
                  )}
                >
                  {state ? <Lamp state={state} className="size-5 shrink-0" label={false} /> : null}
                  <span dir="auto">{node.label}</span>
                </button>
              </div>
            );
          })}
        </div>
      </div>
      </div>
    </div>
  );
}
