import { describe, expect, it } from "vitest";
import coreAr from "./ar";
import coreEn from "./en";
import { digits } from "./digits";
import learnAr from "./packs/learn-ar";
import learnEn from "./packs/learn-en";
import staffAr from "./packs/staff-ar";
import staffEn from "./packs/staff-en";

const PLURAL = /_(zero|one|two|few|many|other)$/;

function leaves(value: unknown, path = ""): Map<string, string> {
  if (typeof value === "string") return new Map([[path, value]]);
  if (typeof value !== "object" || !value) return new Map();
  return new Map(Object.entries(value).flatMap(([key, item]) => [...leaves(item, path ? `${path}.${key}` : key)]));
}
const names = (words: object) => [...new Set([...leaves(words).keys()].map((key) => key.replace(PLURAL, "")))].sort();
const holes = (text: string) => [...text.matchAll(/\{\{(\w+)\}\}/g)].map((match) => match[1]).sort();

describe.each([["core", coreAr, coreEn], ["learn", learnAr, learnEn], ["staff", staffAr, staffEn]])("%s wording", (_name, ar, en) => {
  it("has the same keys in Arabic and English", () => {
    expect(names(en)).toEqual(names(ar));
  });

  it("never leaves a key empty by accident", () => {
    for (const words of [ar, en]) for (const [key, text] of leaves(words)) if (!key.endsWith("_zero")) expect(text.trim(), key).not.toBe("");
  });

  it("keeps the same placeholders in both languages", () => {
    const english = leaves(en);
    for (const [key, text] of leaves(ar)) {
      if (PLURAL.test(key)) continue; // a dual or a zero may spell the number out
      expect(holes(english.get(key) ?? ""), key).toEqual(holes(text));
    }
  });

  it("gives every Arabic plural its six forms", () => {
    const groups = new Map<string, Set<string>>();
    for (const key of leaves(ar).keys()) {
      if (key.startsWith("common.field.")) continue; // "too_many" is a server code, not a plural
      const form = PLURAL.exec(key)?.[1];
      if (form) groups.set(key.replace(PLURAL, ""), (groups.get(key.replace(PLURAL, "")) ?? new Set()).add(form));
    }
    for (const [key, forms] of groups) expect([...forms].sort(), key).toEqual(["few", "many", "one", "other", "two", "zero"]);
  });
});

describe("digits", () => {
  it("changes digits only when Arabic-Indic is chosen", () => {
    expect(digits.apply("12 سؤال")).toBe("12 سؤال");
    digits.arabic = true;
    expect(digits.apply("12 سؤال")).toBe("١٢ سؤال");
    digits.arabic = false;
  });
});
