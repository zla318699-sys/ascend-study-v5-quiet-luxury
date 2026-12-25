import { describe, expect, it } from "vitest";
import { paragraphs, parts, selected, toChars } from "./marks";

const mark = (id: string, start_offset: number, end_offset: number) => ({ id, start_offset, end_offset, tone: "key" as const });

describe("parts", () => {
  it("cuts a line at every edge of a highlight and keeps all of the text", () => {
    const cut = parts("abcdefghij", 100, [mark("one", 102, 105)]);
    expect(cut.map((part) => [part.at, part.text, part.mark?.id ?? null])).toEqual([[100, "ab", null], [102, "cde", "one"], [105, "fghij", null]]);
  });

  it("clips a highlight that runs over several lines", () => {
    expect(parts("abc", 10, [mark("long", 0, 50)])).toEqual([{ at: 10, text: "abc", mark: mark("long", 0, 50) }]);
  });

  it("shows the later of two overlapping highlights", () => {
    expect(parts("abcdef", 0, [mark("a", 0, 4), mark("b", 2, 6)]).map((part) => part.mark?.id)).toEqual(["a", "b", "b"]);
  });

  it("counts whole characters, not halves", () => {
    expect(toChars("a😀b", 3)).toBe(2);
    expect(parts("😀bc", 0, [mark("x", 1, 2)]).map((part) => part.text)).toEqual(["😀", "b", "c"]);
  });
});

describe("paragraphs", () => {
  it("keeps offsets right across empty lines and wide characters", () => {
    expect(paragraphs("ab\n\n😀c\nd")).toEqual([{ text: "ab", at: 0, place: 1 }, { text: "", at: 3, place: null }, { text: "😀c", at: 4, place: 2 }, { text: "d", at: 7, place: 3 }]);
  });
});

describe("selected", () => {
  it("reads offsets across two pieces of text", () => {
    document.body.innerHTML = '<div id="page"><p><span data-at="0">hello </span><span data-at="6">world</span></p></div>';
    const page = document.getElementById("page") as HTMLElement;
    const [first, second] = [...page.querySelectorAll("span")].map((span) => span.firstChild as Text);
    const range = document.createRange();
    range.setStart(first as Text, 2);
    range.setEnd(second as Text, 3);
    getSelection()?.removeAllRanges();
    getSelection()?.addRange(range);
    expect(selected(page, getSelection())).toEqual({ start: 2, end: 9 });
  });

  it("ignores a selection outside the page", () => {
    document.body.innerHTML = '<div id="page"></div><p id="out">text</p>';
    getSelection()?.selectAllChildren(document.getElementById("out") as HTMLElement);
    expect(selected(document.getElementById("page") as HTMLElement, getSelection())).toBeNull();
  });
});
