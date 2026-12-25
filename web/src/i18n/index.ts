import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import type ar from "./ar";
import { digits } from "./digits";

export type Words = typeof ar;
export type Locale = "ar" | "en";

const words: Record<Locale, () => Promise<{ default: Words }>> = {
  ar: () => import("./ar"),
  en: () => import("./en") as unknown as Promise<{ default: Words }>, // same keys, checked by i18n.test.ts
};

/** Both languages stay out of the first bundle: only the one in use is fetched. */
export async function setLocale(locale: Locale): Promise<void> {
  const { default: resource } = await words[locale]();
  if (!i18n.isInitialized) {
    await i18n
      .use(initReactI18next)
      .use({ type: "postProcessor", name: "digits", process: (value: string) => digits.apply(value) })
      .init({
        resources: { [locale]: { app: resource } },
        lng: locale,
        defaultNS: "app",
        interpolation: { escapeValue: false },
        postProcess: ["digits"],
        returnNull: false,
        react: { useSuspense: false },
      });
  } else {
    i18n.addResourceBundle(locale, "app", resource, true, true);
    await i18n.changeLanguage(locale);
  }
  document.documentElement.lang = locale;
  document.documentElement.dir = locale === "ar" ? "rtl" : "ltr";
}

export default i18n;
