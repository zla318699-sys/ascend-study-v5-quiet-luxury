import { CircleCheck, CircleMinus, Download } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button, ButtonLink } from "@/ds/button";
import { Notice } from "@/ds/layout";
import { useInstall } from "@/pwa/install";
import { Doorway } from "./Doorway";

export function Component() {
  const { t } = useTranslation();
  const { state, install } = useInstall();
  const [worker, setWorker] = useState(false);
  useEffect(() => {
    void navigator.serviceWorker?.getRegistration().then((found) => setWorker(Boolean(found?.active)));
  }, []);
  const checks = { secure: isSecureContext, worker, standalone: state === "installed" };
  return (
    <Doorway title={t("auth.install.title")} line={t("auth.install.body")}>
      {state === "installed" ? <Notice tone="good">{t("auth.install.done")}</Notice> : null}
      {state === "ready" ? <Button tone="primary" size="lg" icon={Download} onClick={() => void install()}>{t("auth.install.now")}</Button> : null}
      <div className="mt-6 grid gap-6 sm:grid-cols-2">
        {(["android", "ios"] as const).map((system) => (
          <section key={system}>
            <h2 className="mb-2">{t(`auth.install.${system}`)}</h2>
            <ol className="grid list-decimal gap-1.5 ps-5 text-sm marker:text-accent-ink">
              {t(`auth.install.${system}Steps`, { returnObjects: true }).map((step) => <li key={step}>{step}</li>)}
            </ol>
          </section>
        ))}
      </div>
      <h2 className="mt-8 mb-2">{t("auth.install.status")}</h2>
      <ul className="grid gap-1 text-sm">
        {(Object.keys(checks) as (keyof typeof checks)[]).map((key) => (
          <li key={key} className="flex items-center gap-2">
            {checks[key] ? <CircleCheck aria-hidden className="size-5 text-good" /> : <CircleMinus aria-hidden className="size-5 text-muted" />}
            {t(`auth.install.checks.${key}`)}: {checks[key] ? t("auth.install.yes") : t("auth.install.no")}
          </li>
        ))}
      </ul>
      {isSecureContext ? null : <p className="mt-3 text-sm text-muted">{t("auth.install.secure")}</p>}
      <ButtonLink to="/" className="mt-8">{t("common.do.goHome")}</ButtonLink>
    </Doorway>
  );
}
