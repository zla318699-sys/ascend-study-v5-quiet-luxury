import { useQuery } from "@tanstack/react-query";
import { FilePenLine, LogOut, Moon, Search, Sun } from "lucide-react";
import { lazy, Suspense, useEffect, useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { Outlet, ScrollRestoration, useLocation, useMatches, useNavigate, useNavigation } from "react-router";
import { useRegisterSW } from "virtual:pwa-register/react";
import { api, forgetToken, ok } from "@/api/client";
import { queries, useAction } from "@/api/query";
import { useMe } from "@/api/session";
import { useMode } from "@/app/appearance";
import { command, useCommand } from "@/app/command/store";
import { Nova } from "@/app/nova/Nova";
import { Go, IconButton } from "@/ds/button";
import { cx } from "@/ds/cx";
import { OfflineBanner, Toasts } from "@/ds/layout";
import { toast } from "@/ds/toast";
import { homeOf } from "@/app/paths";
import { useSaveLook, useSettingsSync } from "./look";
import { extras, isAt, placesFor, pocketFor, type Place } from "./nav";

const CommandCenter = lazy(() => import("@/app/command/CommandCenter"));

/** Route handle: `quiet` screens (a running session or exam) keep everything else out of sight. */
export interface Handle {
  quiet?: boolean;
}

export function Shell() {
  const { t } = useTranslation();
  const matches = useMatches();
  const quiet = matches.some((match) => (match.handle as Handle | undefined)?.quiet);
  const busy = useNavigation().state === "loading";
  useSettingsSync();
  useUpdatePrompt();
  return (
    <div className={cx("min-h-dvh", !quiet && "lg:grid lg:grid-cols-[auto_minmax(0,1fr)]")}>
      <a href="#main" className="sr-only z-70 rounded-control bg-action px-5 py-3 text-on-action focus:not-sr-only focus:fixed focus:start-4 focus:top-4">
        {t("common.skip")}
      </a>
      {busy ? <div aria-hidden className="fixed inset-x-0 top-0 z-60 h-0.75 origin-[0_0] animate-pulse bg-accent" /> : null}
      {quiet ? null : <Rail />}
      <div className="flex min-h-dvh min-w-0 flex-col">
        {quiet ? null : <TopBar />}
        <OfflineBanner />
        <main id="main" tabIndex={-1} className={cx("relative flex-1 outline-none", !quiet && "pb-[calc(4.5rem+env(safe-area-inset-bottom))] lg:pb-0")}>
          <Outlet />
        </main>
      </div>
      {quiet ? null : <Pocket />}
      <Command />
      <Toasts />
      <ScrollRestoration />
    </div>
  );
}

function useUpdatePrompt() {
  const { t } = useTranslation();
  const { needRefresh: [ready], updateServiceWorker } = useRegisterSW({ immediate: true });
  useEffect(() => {
    if (ready) toast.note(t("shell.update.ready"), { label: t("shell.update.action"), run: () => void updateServiceWorker(true) });
  }, [ready, t, updateServiceWorker]);
}

export function Mark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 40 60" aria-hidden className={cx("text-accent", className)} fill="none" stroke="currentColor" strokeWidth="1.800" strokeLinecap="round" strokeLinejoin="round">
      <path d="M2 58V25C2 13 10 5 20 2c10 3 18 11 18 23v33" />
      <path d="M20 2v12M14 21l6-7 6 7zM14 21h12l-2 14h-8zM17.500 39h5" />
      <path d="M20 24c2.300 2.600 2.500 4 2.500 5a2.500 2.500 0 0 1-5 0c0-1 .2-2.400 2.500-5z" fill="var(--glow)" stroke="none" />
    </svg>
  );
}

function PlaceLink({ place, places, slim }: { place: Place; places: Place[]; slim?: boolean }) {
  const { t } = useTranslation();
  const { pathname } = useLocation();
  const here = isAt(place, pathname, places);
  const Icon = place.icon;
  return (
    <Go
      to={place.to}
      data-nav
      aria-current={here ? "page" : undefined}
      className={cx(
        "group flex min-w-11 items-center rounded-control no-underline",
        slim ? "flex-1 flex-col justify-center gap-0 py-1 text-xs" : "flex-col gap-0.5 px-1 py-1 text-center text-xs xl:flex-row xl:gap-3.5 xl:px-2.5 xl:text-start xl:text-sm",
        here ? "font-semibold text-chrome-ink" : "text-chrome-muted hover:text-chrome-ink",
      )}
    >
      <span className="niche-icon">
        <Icon className={cx("size-5", here && "text-chrome dark:text-on-accent")} strokeWidth={here ? 2 : 1.6} />
      </span>
      <span className="leading-tight">{t(`shell.nav.${place.label}`)}</span>
    </Go>
  );
}

function Rail() {
  const { t } = useTranslation();
  const { role, tenant } = useMe();
  const places = placesFor(role);
  return (
    <aside className="on-chrome sticky top-0 hidden h-dvh w-24 flex-col bg-chrome text-chrome-ink lg:flex xl:w-60">
      <div aria-hidden className="tiled pointer-events-none absolute inset-0 opacity-[0.045]" />
      <div aria-hidden className="pointer-events-none absolute inset-y-0 end-0 w-px bg-linear-to-b from-accent/70 via-accent/25 to-accent/70" />
      <Go to={homeOf(role)} data-nav className="relative flex flex-col items-center gap-2 px-3 pt-5 pb-4 no-underline xl:flex-row xl:gap-3.5 xl:px-5">
        <Mark className="h-13 w-9" />
        <span className="hidden min-w-0 xl:block">
          <span lang="en" className="block text-xl leading-tight font-light tracking-[0.14em]">ASCEND</span>
          <bdi className="block truncate text-xs text-chrome-muted">{tenant}</bdi>
        </span>
      </Go>
      <nav aria-label={t("shell.nav.label")} className="relative flex-1 overflow-y-auto px-2 pb-4 [scrollbar-width:none] xl:px-3">
        <ul className="grid gap-0.5">
          {places.map((place) => (
            <li key={place.to}><PlaceLink place={place} places={places} /></li>
          ))}
        </ul>
      </nav>
      <div className="relative border-t border-chrome-soft px-2 py-2 xl:px-3">
        <PlaceLink place={extras.settings} places={places} />
      </div>
    </aside>
  );
}

function Pocket() {
  const { t } = useTranslation();
  const { role } = useMe();
  const places = pocketFor(role);
  return (
    <nav aria-label={t("shell.nav.label")} className="on-chrome fixed inset-x-0 bottom-0 z-40 flex border-t border-accent/35 bg-chrome px-1 pb-[env(safe-area-inset-bottom)] lg:hidden">
      {places.map((place) => <PlaceLink key={place.to} place={place} places={places} slim />)}
    </nav>
  );
}

function TopBar() {
  const { t } = useTranslation();
  const { role, name } = useMe();
  return (
    <header className="sticky top-0 z-30 flex h-16 items-center gap-2 bg-linear-to-b from-canvas via-canvas/90 to-transparent px-4 sm:px-8">
      <Go to={homeOf(role)} data-nav aria-label={t("shell.nav.home")} className="tap grid place-items-center text-action-ink lg:hidden"><Mark className="h-10 w-7" /></Go>
      <button
        type="button"
        onClick={() => command.open()}
        className="flex h-11 min-w-0 flex-1 items-center gap-3 rounded-full border border-line bg-surface/80 px-4 text-start text-sm text-muted hover:border-edge lg:max-w-md"
      >
        <Search aria-hidden className="size-4.5" strokeWidth={1.75} />
        <span className="truncate">{t("shell.command.open")}</span>
        <kbd dir="ltr" className="ms-auto hidden rounded-xs border border-line bg-raised px-1.5 text-xs lg:block">Ctrl K</kbd>
      </button>
      <div className="ms-auto flex items-center gap-1">
        {role === "student" ? <><Running /><Nova /></> : null}
        <span className={role === "student" ? "hidden sm:block" : undefined}><ModeToggle /></span>
        <Account name={name} />
      </div>
    </header>
  );
}

/** A forgotten exam clock keeps running, so it stays visible from everywhere. */
function Running() {
  const { t } = useTranslation();
  const { data } = useQuery({ queryKey: ["attempts"], queryFn: ({ signal }) => ok(api.GET("/api/v1/exams/attempts", { signal })) });
  const open = data?.items.find((item) => item.status === "in_progress");
  return open ? (
    <Go to={`/exams/attempts/${open.id}`} className="tap inline-flex items-center gap-2 rounded-full bg-warn-soft px-3 text-sm font-semibold text-warn no-underline">
      <FilePenLine aria-hidden className="size-4.5" />
      <span className="hidden sm:inline">{t("shell.running.exam")}</span>
      <span className="sr-only sm:hidden">{t("shell.running.exam")}</span>
    </Go>
  ) : null;
}

function ModeToggle() {
  const { t } = useTranslation();
  const mode = useMode();
  const save = useSaveLook();
  return (
    <IconButton
      icon={mode === "dark" ? Sun : Moon}
      label={mode === "dark" ? t("shell.theme.toLight") : t("shell.theme.toDark")}
      onClick={() => save({ theme: mode === "dark" ? "light" : "dark" })}
    />
  );
}

export function useSignOut() {
  const navigate = useNavigate();
  return useAction(() => ok(api.POST("/api/v1/auth/logout")), {
    keep: true,
    then: () => {
      forgetToken();
      queries.clear();
      void navigate("/login?reason=out");
    },
  });
}

function Account({ name }: { name: string }) {
  const { t } = useTranslation();
  const { role, tenant, many } = useMe();
  const id = useId();
  const signOut = useSignOut();
  const item = "tap flex w-full items-center rounded-control px-3 text-start text-sm font-semibold text-text no-underline hover:bg-action-soft";
  const hide = () => document.getElementById(id)?.hidePopover();
  return (
    <>
      <button type="button" popoverTarget={id} aria-label={t("shell.user.menu")} className="tap grid place-items-center rounded-full">
        <span aria-hidden className="grid size-9 place-items-center rounded-full border border-accent/60 bg-accent-soft font-semibold text-accent-ink">{[...name.trim()][0] ?? "?"}</span>
      </button>
      <div id={id} popover="auto" className="glass fixed inset-[4rem_auto_auto_1rem] w-64 rounded-card p-2 text-text sm:left-8 ltr:right-4 ltr:left-auto ltr:sm:right-8">
        <div className="px-3 py-2">
          <p className="font-semibold"><bdi>{name}</bdi></p>
          <p className="text-sm text-muted">{t(`common.role.${role}`)}، <bdi>{tenant}</bdi></p>
        </div>
        {role === "student" ? <Go to="/achievements" onClick={hide} className={item}>{t("shell.user.achievements")}</Go> : null}
        <Go to="/settings" onClick={hide} className={item}>{t("shell.user.settings")}</Go>
        {many ? <Go to="/workspaces" onClick={hide} className={item}>{t("shell.user.switch")}</Go> : null}
        <button type="button" onClick={() => signOut.mutate()} className={cx(item, "gap-2 text-bad")}>
          <LogOut aria-hidden className="size-4.5 rtl:-scale-x-100" strokeWidth={1.75} /> {t("shell.user.signOut")}
        </button>
      </div>
    </>
  );
}

function Command() {
  const state = useCommand();
  const [ever, setEver] = useState(false);
  if (state && !ever) setEver(true);
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        command.open();
      }
    };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  }, []);
  return ever ? (
    <Suspense>
      <CommandCenter key={state ? "open" : "closed"} open={Boolean(state)} initial={state?.text ?? ""} onClose={command.close} />
    </Suspense>
  ) : null;
}
