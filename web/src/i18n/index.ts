import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import type core from "./ar";
import { digits } from "./digits";
import type learn from "./packs/learn-ar";
import type staff from "./packs/staff-ar";

export type Words = typeof core & typeof learn & typeof staff;
export type Locale = "ar" | "en";
export type Pack = "core" | "learn" | "staff";

type Load = () => Promise<{ default: object }>;
const packs: Record<Pack, Record<Locale, Load>> = {
  core: { ar: () => import("./ar"), en: () => import("./en") },
  learn: { ar: () => import("./packs/learn-ar"), en: () => import("./packs/learn-en") },
  staff: { ar: () => import("./packs/staff-ar"), en: () => import("./packs/staff-en") },
};
const wanted = new Set<Pack>(["core"]);
const loaded = new Set<string>();

async function fill(locale: Locale): Promise<void> {
  await Promise.all(
    [...wanted].map(async (pack) => {
      const mark = `${locale}/${pack}`;
      if (loaded.has(mark)) return;
      const { default: words } = await packs[pack][locale]();
      i18n.addResourceBundle(locale, "app", words, true, true);
      loaded.add(mark);
    }),
  );
}

/** Words travel with the screens that use them, and only in the language on screen. */
export async function need(pack: Pack): Promise<void> {
  wanted.add(pack);
  await fill(i18n.language as Locale);
}

export async function setLocale(locale: Locale): Promise<void> {
  if (!i18n.isInitialized) {
    await i18n
      .use(initReactI18next)
      .use({ type: "postProcessor", name: "digits", process: (value: string) => digits.apply(value) })
      .init({
        resources: {},
        lng: locale,
        defaultNS: "app",
        interpolation: { escapeValue: false },
        postProcess: ["digits"],
        returnNull: false,
        react: { useSuspense: false },
      });
  }
  await fill(locale);
  await i18n.changeLanguage(locale);
  document.documentElement.lang = locale;
  document.documentElement.dir = locale === "ar" ? "rtl" : "ltr";
}

export default i18n;
