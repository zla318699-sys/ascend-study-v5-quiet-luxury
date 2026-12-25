import { Armchair, Award, Castle, ClipboardList, LogOut, Moon, NotebookPen, NotebookTabs, Settings2, Smartphone, Sun, type LucideIcon } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useMe } from "@/api/session";
import { useMode } from "@/app/appearance";
import { useSaveLook } from "@/app/shell/look";
import { placesFor, pocketFor } from "@/app/shell/nav";
import { useSignOut } from "@/app/shell/Shell";
import { Button, Go } from "@/ds/button";
import { Page } from "@/ds/layout";

interface Link { to: string; name: string; icon: LucideIcon }

/** Everything that does not fit under a thumb, on one screen. */
export function Component() {
  const { t } = useTranslation();
  const { role, name, tenant } = useMe();
  const mode = useMode();
  const save = useSaveLook();
  const signOut = useSignOut();
  const student = role === "student";
  const pocket = new Set(pocketFor(role).map((place) => place.to));
  const places: Link[] = placesFor(role).filter((place) => !pocket.has(place.to)).map((place) => ({ to: place.to, name: t(`shell.nav.${place.label}`), icon: place.icon }));
  const yours: Link[] = [
    ...(student
      ? [
          { to: "/room", name: t("study.room"), icon: Armchair }, { to: "/mistakes", name: t("mistake.page"), icon: NotebookTabs }, { to: "/notes", name: t("notes.title"), icon: NotebookPen },
          { to: "/classes", name: t("classes.title"), icon: ClipboardList }, { to: "/memory/palace", name: t("palace.title"), icon: Castle }, { to: "/achievements", name: t("achievements.title"), icon: Award },
        ]
      : []),
    { to: "/settings", name: t("settings.title"), icon: Settings2 }, { to: "/install", name: t("settings.install"), icon: Smartphone },
  ];
  return (
    <Page title={t("more.title")} lead={<><bdi>{name}</bdi>، {t(`common.role.${role}`)}، <bdi>{tenant}</bdi></>} width="text">
      <div className="grid gap-8">
        {([["study", places], ["you", yours]] as const).map(([key, links]) => (
          <section key={key}>
            <h2 className="mb-3 text-sm text-muted">{t(key === "study" && !student ? "more.work" : `more.${key}`)}</h2>
            <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3">
              {links.map((link) => (
                <li key={link.to}>
                  <Go to={link.to} className="paper flex min-h-28 flex-col justify-between gap-4 rounded-card p-4 text-text no-underline hover:shadow-lift">
                    <link.icon aria-hidden className="size-7 text-accent-ink" strokeWidth={1.4} /><span className="leading-snug font-semibold">{link.name}</span>
                  </Go>
                </li>
              ))}
            </ul>
          </section>
        ))}
        <div className="flex flex-wrap gap-3 border-t border-line pt-6">
          <Button icon={mode === "dark" ? Sun : Moon} onClick={() => save({ theme: mode === "dark" ? "light" : "dark" })}>{mode === "dark" ? t("shell.theme.toLight") : t("shell.theme.toDark")}</Button>
          <Button tone="danger" icon={LogOut} busy={signOut.isPending} onClick={() => signOut.mutate()}>{t("shell.user.signOut")}</Button>
        </div>
      </div>
    </Page>
  );
}
