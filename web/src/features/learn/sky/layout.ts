import type { Schemas } from "@/api/client";

type Node = Pick<Schemas["UniverseNode"], "id" | "subject_id">;
type Edge = Pick<Schemas["UniverseEdge"], "from_id" | "to_id" | "kind">;

export interface Placed {
  id: string;
  /** How many concepts must come before it, counted along the longest way. */
  column: number;
  /** In half steps, so that uneven columns can be centred. */
  row: number;
}

export interface Sky {
  stars: Placed[];
  columns: number;
  rows: number;
}

/** Places a subject's concepts so that every prerequisite stands before what it opens. */
export function constellation(nodes: readonly Node[], edges: readonly Edge[]): Sky {
  const ids = new Set(nodes.map((node) => node.id));
  const before = new Map<string, string[]>(nodes.map((node) => [node.id, []]));
  for (const edge of edges) if (edge.kind === "prerequisite" && ids.has(edge.from_id) && ids.has(edge.to_id)) before.get(edge.to_id)?.push(edge.from_id);
  const depth = new Map<string, number>();
  const find = (id: string, trail: readonly string[]): number => {
    const known = depth.get(id);
    if (known !== undefined) return known;
    const value = Math.max(-1, ...(before.get(id) ?? []).filter((item) => !trail.includes(item)).map((item) => find(item, [...trail, id]))) + 1;
    depth.set(id, value);
    return value;
  };
  const columns: string[][] = [];
  for (const node of nodes) (columns[find(node.id, [])] ??= []).push(node.id);
  const tallest = Math.max(1, ...columns.map((column) => column.length));
  return {
    columns: columns.length,
    rows: tallest * 2,
    stars: columns.flatMap((column, at) => column.map((id, index) => ({ id, column: at, row: tallest - column.length + index * 2 }))),
  };
}

/** A small, repeatable wobble, so that a sky does not look like a table. */
export function wobble(id: string): { x: number; y: number } {
  let hash = 7;
  for (const char of id) hash = (hash * 31 + char.charCodeAt(0)) >>> 0;
  return { x: ((hash % 100) / 100 - 0.5) * 2, y: (((hash >>> 8) % 100) / 100 - 0.5) * 2 };
}
