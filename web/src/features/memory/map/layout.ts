import type { Schemas } from "@/api/client";

type Node = Pick<Schemas["MindmapNodeView"], "id" | "parent_id" | "x" | "y">;
export interface Spot { x: number; y: number }

export const COLUMN = 224;
export const ROW = 74;

/** Every node below `id`, however deep. */
export function below(nodes: readonly Node[], id: string): string[] {
  const children = nodes.filter((node) => node.parent_id === id);
  return children.flatMap((child) => [child.id, ...below(nodes, child.id)]);
}

/**
 * Hangs the main branches on both sides of the subject, filling the lighter side first. A place the learner chose by
 * hand always wins over the computed one.
 */
export function arrange(nodes: readonly Node[], first: "right" | "left" = "right"): Map<string, Spot> {
  const ids = new Set(nodes.map((node) => node.id));
  const of = (parent: string | null) => nodes.filter((node) => (node.parent_id && ids.has(node.parent_id) ? node.parent_id : null) === parent);
  const leaves = (id: string): number => Math.max(1, of(id).reduce((sum, child) => sum + leaves(child.id), 0));
  const sides = { right: [] as string[], left: [] as string[] };
  const weight = { right: 0, left: 0 };
  const second = first === "right" ? "left" : "right";
  for (const branch of of(null)) {
    const side = weight[first] <= weight[second] ? first : second;
    sides[side].push(branch.id);
    weight[side] += leaves(branch.id);
  }
  const spots = new Map<string, Spot>();
  const hang = (id: string, depth: number, top: number, turn: number) => {
    spots.set(id, { x: turn * COLUMN * depth, y: (top + leaves(id) / 2) * ROW });
    let at = top;
    for (const child of of(id)) {
      hang(child.id, depth + 1, at, turn);
      at += leaves(child.id);
    }
  };
  for (const side of ["right", "left"] as const) {
    let at = -weight[side] / 2;
    for (const id of sides[side]) {
      hang(id, 1, at, side === "right" ? 1 : -1);
      at += leaves(id);
    }
  }
  for (const node of nodes) if (node.x !== null && node.y !== null) spots.set(node.id, { x: node.x, y: node.y });
  return spots;
}

export interface Bounds { left: number; top: number; width: number; height: number }

export function bounds(spots: Iterable<Spot>, margin = { x: 130, y: 60 }): Bounds {
  let [left, right, top, bottom] = [0, 0, 0, 0];
  for (const { x, y } of spots) {
    left = Math.min(left, x);
    right = Math.max(right, x);
    top = Math.min(top, y);
    bottom = Math.max(bottom, y);
  }
  return { left: left - margin.x, top: top - margin.y, width: right - left + 2 * margin.x, height: bottom - top + 2 * margin.y };
}
