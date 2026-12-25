import type { Schemas } from "@/api/client";

export type Mark = Pick<Schemas["HighlightView"], "id" | "tone" | "start_offset" | "end_offset">;

export interface Part {
  /** Where this text starts in the page, counted in characters as the server counts them. */
  at: number;
  text: string;
  mark: Mark | null;
}

/** The server counts whole characters; the browser counts UTF-16 halves. They differ only for rare signs and emoji. */
export const toChars = (text: string, units: number): number => [...text.slice(0, units)].length;

/** The page's lines with their offsets. `place` numbers the ones that hold text; empty lines have none. */
export function paragraphs(body: string): { text: string; at: number; place: number | null }[] {
  let at = 0;
  let count = 0;
  return body.split("\n").map((text) => {
    const line = { text, at, place: text.trim() ? ++count : null };
    at += [...text].length + 1;
    return line;
  });
}

/** Cuts one paragraph wherever a highlight begins or ends. Where two overlap, the later one is shown. */
export function parts(line: string, start: number, marks: readonly Mark[]): Part[] {
  const chars = [...line];
  const end = start + chars.length;
  const cuts = new Set([start, end]);
  for (const mark of marks) for (const at of [mark.start_offset, mark.end_offset]) if (at > start && at < end) cuts.add(at);
  const edges = [...cuts].sort((a, b) => a - b);
  return edges.slice(0, -1).map((from, index) => ({
    at: from,
    text: chars.slice(from - start, (edges[index + 1] ?? end) - start).join(""),
    mark: marks.findLast((mark) => mark.start_offset <= from && mark.end_offset > from) ?? null,
  }));
}

/** Turns what the reader selected into offsets, using the `data-at` written on every piece of text. */
export function selected(root: HTMLElement, selection: Selection | null): { start: number; end: number } | null {
  if (!selection || selection.isCollapsed || selection.rangeCount === 0) return null;
  const range = selection.getRangeAt(0);
  if (!root.contains(range.commonAncestorContainer)) return null;
  const place = (node: Node, offset: number): number | null => {
    const piece = (node instanceof Element ? (node.childNodes[offset] ?? node) : node).parentElement?.closest<HTMLElement>("[data-at]");
    return piece?.dataset.at && node instanceof Text ? Number(piece.dataset.at) + toChars(node.data, offset) : null;
  };
  const start = place(range.startContainer, range.startOffset);
  const end = place(range.endContainer, range.endOffset);
  return start !== null && end !== null && end > start ? { start, end } : null;
}
