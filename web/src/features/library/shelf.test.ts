import { expect, it } from "vitest";
import { onShelf } from "./shelf";

const doc = (id: string, kind: "study_guide" | "exam" | "exam_solution" | "other", year: number | null = null, paired_document_id: string | null = null) => ({ id, kind, year, title: id, paired_document_id });

it("stands every exam next to its own solutions, newest first, and loses nothing", () => {
  const docs = [doc("s24", "exam_solution", 2024, "e24"), doc("x", "other"), doc("e24", "exam", 2024), doc("orphan", "exam_solution", 2020, "gone"), doc("e25", "exam", 2025), doc("g", "study_guide"), doc("s25", "exam_solution", 2025, "e25")];
  expect(onShelf(docs).map((item) => item.id)).toEqual(["g", "e25", "s25", "e24", "s24", "orphan", "x"]);
});
