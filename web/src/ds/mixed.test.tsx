import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Code, pieces, Prose } from "./mixed";

const ltr = (text: string) => pieces(text).filter((piece) => piece.ltr).map((piece) => piece.text);
const joined = (text: string) => pieces(text).map((piece) => piece.text).join("");

describe("pieces", () => {
  it.each([
    ["الأولويات متساوية في كل السويتشات. STP بيختار الرئيسي على أساس إيه؟", ["STP"]],
    ["تلات سويتشات أولوياتهم: SW1 = 32768، وSW2 = 4096.", ["SW1 = 32768", "SW2 = 4096"]],
    ["المسار هو ..\\Pictures\\a.png من جوه Docs", ["..\\Pictures\\a.png", "Docs"]],
    ["دي خطوة التعلّم (Learning).", ["(Learning)"]],
    ["مكتوب بـ .NET", [".NET"]],
    ["العدّاد بيبقى PC + 1 بعد الجلب", ["PC + 1"]],
  ])("isolates only the Latin part of %s", (text, expected) => {
    expect(ltr(text)).toEqual(expected);
    expect(joined(text)).toBe(text);
  });

  it("leaves plain numbers to the sentence around them", () => {
    expect(ltr("عندك 12 سؤال في 3 أيام.")).toEqual([]);
  });

  it("puts the sign of a negative number before it", () => {
    expect(ltr("النتيجة 128- في التمثيل بإشارة")).toEqual(["-128"]);
  });
});

describe("Prose", () => {
  it("renders markup from content as text", () => {
    const { container } = render(<Prose text={'<img src=x onerror="alert(1)">'} />);
    expect(container.querySelector("img")).toBeNull();
    expect(container.textContent).toContain("<img");
  });

  it("builds lists, inline code and code blocks", () => {
    const { container } = render(<Prose text={"سطر أول\n- بند أول\n- بند تاني\n```vb\nDim x As Integer = 5\n```"} />);
    expect(container.querySelectorAll("li")).toHaveLength(2);
    expect(container.querySelector("pre")).toHaveAttribute("dir", "ltr");
  });
});

describe("Code", () => {
  it("marks the current line for assistive technology", () => {
    const { container } = render(<Code code={"a\nb\nc"} current={2} />);
    expect(container.querySelector('[aria-current="step"]')?.textContent).toContain("b");
  });
});
