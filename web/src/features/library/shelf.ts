import type { Schemas } from "@/api/client";

type Doc = Pick<Schemas["DocumentView"], "id" | "kind" | "year" | "title" | "paired_document_id">;

/** The guide first, then every exam with its own solutions beside it, newest first, then the rest. */
export function onShelf<Item extends Doc>(docs: readonly Item[]): Item[] {
  const newest = (a: Item, b: Item) => (b.year ?? 0) - (a.year ?? 0) || a.title.localeCompare(b.title, "ar");
  const of = (kind: Doc["kind"]) => docs.filter((doc) => doc.kind === kind).sort(newest);
  const solutions = of("exam_solution");
  const exams = of("exam");
  const paired = exams.flatMap((exam) => [exam, ...solutions.filter((doc) => doc.paired_document_id === exam.id)]);
  return [...of("study_guide"), ...paired, ...solutions.filter((doc) => !exams.some((exam) => exam.id === doc.paired_document_id)), ...of("other")];
}
