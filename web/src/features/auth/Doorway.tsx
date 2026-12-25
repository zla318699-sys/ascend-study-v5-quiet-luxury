import { Languages, Moon, Sun } from "lucide-react";
import { useEffect, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { setLook, useLook, useMode } from "@/app/appearance";
import { Mark } from "@/app/shell/Shell";
import { Button, IconButton } from "@/ds/button";
import { Toasts } from "@/ds/layout";
import { setLocale } from "@/i18n";

/** The threshold: the lit room beside one short form. Used wherever nobody is fully signed in yet. */
export function Doorway({ title, line, children }: { title: string; line?: string; children: ReactNode }) {
  const { t, i18n } = useTranslation();
  const { palette } = useLook();
  const mode = useMode();
  useEffect(() => {
    document.title = `${title} | ASCEND STUDY`;
  }, [title]);
  const other = i18n.language === "en" ? "ar" : "en";
  return (
    <div className="grid min-h-dvh lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]">
      <main className="order-2 flex flex-col px-6 py-6 sm:px-12 lg:order-1">
        <div className="flex items-center justify-between">
          <span className="flex items-center gap-3">
            <Mark className="h-12 w-8" />
            <span lang="en" className="text-xl font-light tracking-[0.14em]">ASCEND</span>
          </span>
          <span className="flex items-center">
            <Button
              tone="plain" size="sm" icon={Languages} lang={other}
              onClick={() => { setLook({ locale: other }); void setLocale(other); }}
            >
              {other === "ar" ? "العربية" : "English"}
            </Button>
            <IconButton
              icon={mode === "dark" ? Sun : Moon}
              label={mode === "dark" ? t("shell.theme.toLight") : t("shell.theme.toDark")}
              onClick={() => setLook({ theme: mode === "dark" ? "light" : "dark" })}
            />
          </span>
        </div>
        <div className="m-auto w-full max-w-md py-10">
          <h1 className="text-display">{title}</h1>
          {line ? <p className="mt-3 mb-8 text-muted">{line}</p> : <div className="mb-8" />}
          {children}
        </div>
      </main>
      <div aria-hidden className="relative order-1 h-48 overflow-hidden bg-chrome sm:h-64 lg:order-2 lg:h-auto">
        <img
          key={`${palette}-${mode}`} alt="" src={`/art/v1/room/${palette}-${mode}.avif`}
          className="absolute inset-0 size-full object-cover object-[50%_62%]"
          onError={(event) => { event.currentTarget.hidden = true; }}
        />
        <div className="absolute inset-0 bg-linear-to-t from-chrome/35 to-transparent" />
      </div>
      <Toasts />
    </div>
  );
}
