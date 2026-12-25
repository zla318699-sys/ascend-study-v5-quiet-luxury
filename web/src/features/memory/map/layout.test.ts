import * as fc from "fast-check";
import { describe, expect, it } from "vitest";
import { arrange, below, bounds, ROW } from "./layout";

const node = (id: string, parent_id: string | null = null, x: number | null = null, y: number | null = null) => ({ id, parent_id, x, y });

describe("arrange", () => {
  it("balances the main branches on both sides, starting where the language starts", () => {
    const nodes = [node("a"), node("a1", "a"), node("a2", "a"), node("b"), node("c")];
    const spots = arrange(nodes, "right");
    expect(spots.get("a")?.x).toBeGreaterThan(0);
    expect(spots.get("b")?.x).toBeLessThan(0);
    expect(spots.get("c")?.x).toBeLessThan(0);
    expect(spots.get("a1")?.x).toBeGreaterThan(spots.get("a")?.x ?? 0);
    expect(arrange(nodes, "left").get("a")?.x).toBeLessThan(0);
  });

  it("keeps a place chosen by hand", () => {
    expect(arrange([node("a", null, -40, 95)]).get("a")).toEqual({ x: -40, y: 95 });
  });

  it("never puts two ideas on the same place, whatever the tree", () => {
    fc.assert(
      fc.property(fc.array(fc.nat(), { minLength: 1, maxLength: 40 }), (picks) => {
        const nodes = picks.map((pick, index) => node(String(index), index && pick % 3 ? String(pick % index) : null));
        const spots = [...arrange(nodes).values()];
        expect(spots).toHaveLength(nodes.length);
        for (const [i, a] of spots.entries()) for (const b of spots.slice(i + 1)) expect(Math.abs(a.x - b.x) >= 1 || Math.abs(a.y - b.y) >= ROW / 2).toBe(true);
      }),
    );
  });
});

it("finds a whole branch", () => {
  const nodes = [node("a"), node("b", "a"), node("c", "b"), node("d")];
  expect(below(nodes, "a")).toEqual(["b", "c"]);
});

it("always includes the subject in the middle", () => {
  const box = bounds([{ x: 300, y: 10 }]);
  expect(box.left).toBeLessThan(0);
  expect(box.left + box.width).toBeGreaterThan(300);
});
