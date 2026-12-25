import { describe, expect, it } from "vitest";
import { constellation } from "./layout";

const node = (id: string) => ({ id, subject_id: "s" });
const need = (from_id: string, to_id: string) => ({ from_id, to_id, kind: "prerequisite" as const });
const at = (sky: ReturnType<typeof constellation>, id: string) => sky.stars.find((star) => star.id === id);

describe("constellation", () => {
  it("puts every prerequisite before what it opens, along the longest way", () => {
    const sky = constellation(["a", "b", "c", "d"].map(node), [need("a", "b"), need("b", "c"), need("a", "c"), need("c", "d")]);
    expect(["a", "b", "c", "d"].map((id) => at(sky, id)?.column)).toEqual([0, 1, 2, 3]);
    expect(sky.columns).toBe(4);
  });

  it("centres short columns against tall ones", () => {
    const sky = constellation(["a", "b", "c", "d"].map(node), [need("a", "b"), need("a", "c"), need("a", "d")]);
    expect(sky.rows).toBe(6);
    expect(at(sky, "a")?.row).toBe(2);
    expect(["b", "c", "d"].map((id) => at(sky, id)?.row)).toEqual([0, 2, 4]);
  });

  it("ignores related links and survives a circle in the data", () => {
    const sky = constellation(["a", "b"].map(node), [need("a", "b"), need("b", "a"), { from_id: "a", to_id: "b", kind: "related" }]);
    expect(sky.stars).toHaveLength(2);
  });

  it("holds an empty subject", () => {
    expect(constellation([], [])).toEqual({ stars: [], columns: 0, rows: 2 });
  });
});
