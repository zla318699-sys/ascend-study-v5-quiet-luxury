import { CircleAlert, CircleCheck, Info, TriangleAlert, WifiOff, X, type LucideIcon } from "lucide-react";
import { useEffect, useRef, useSyncExternalStore, type ReactNode, type RefObject } from "react";
import { useTranslation } from "react-i18next";
import type { UseQueryResult } from "@tanstack/react-query";
import { ApiError } from "@/api/client";
import { useFormat } from "@/i18n/format";
import { Button, ButtonLink, IconButton } from "./button";
import { cx } from "./cx";
import { toast, useToasts } from "./toast";

/** Names the browser tab and moves focus to the screen's heading after navigation, so screen readers start there. */
export function useHeading(title: string): RefObject<HTMLHeadingElement | null> {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    document.title = `${title} | ASCEND STUDY`;
  }, [title]);
  useEffect(() => {
    if (document.activeElement === document.body || document.activeElement?.closest("[data-nav]")) heading.current?.focus({ preventScroll: true });
  }, []);
  return heading;
}

export function Page({ title, lead, actions, children, width = "wide", hideTitle, eyebrow }: {
  title: string; lead?: ReactNode; actions?: ReactNode; children: ReactNode; width?: "wide" | "text" | "full"; hideTitle?: boolean; eyebrow?: ReactNode;
}) {
  const heading = useHeading(title);
  return (
    <div className={cx("mx-auto w-full px-4 pt-6 pb-16 sm:px-8", width === "wide" && "max-w-[86rem]", width === "text" && "max-w-3xl")}>
      <header className={cx("mb-7 flex flex-wrap items-end justify-between gap-x-8 gap-y-4", hideTitle && "sr-only")}>
        <div className="max-w-2xl">
          {eyebrow ? <div className="mb-1 text-sm text-muted">{eyebrow}</div> : null}
          <h1 ref={heading} tabIndex={-1} className="text-3xl outline-none">{title}</h1>
          {lead ? <p className="mt-1.5 text-muted">{lead}</p> : null}
        </div>
        {actions ? <div className="flex flex-wrap gap-3">{actions}</div> : null}
      </header>
      {children}
    </div>
  );
}

export function Panel({ title, action, children, className, as: Tag = "section", tone = "paper", level = 2 }: {
  title?: ReactNode; action?: ReactNode; children: ReactNode; className?: string; as?: "section" | "div" | "article" | "li"; tone?: "paper" | "sunken" | "chrome" | "bare"; level?: 2 | 3;
}) {
  const Heading = level === 2 ? "h2" : "h3";
  return (
    <Tag
      className={cx(
        "min-w-0 rounded-card",
        tone === "paper" && "paper p-5 sm:p-6",
        tone === "sunken" && "border border-line bg-sunken p-5 sm:p-6",
        tone === "chrome" && "on-chrome bg-chrome p-5 text-chrome-ink shadow-lift sm:p-6",
        className,
      )}
    >
      {title ? (
        <div className="mb-4 flex min-h-8 items-center justify-between gap-4">
          <Heading className="text-lg">{title}</Heading>
          {action}
        </div>
      ) : null}
      {children}
    </Tag>
  );
}

const TONES = {
  plain: "bg-sunken text-text border-line",
  good: "bg-good-soft text-good border-good/30",
  warn: "bg-warn-soft text-warn border-warn/30",
  bad: "bg-bad-soft text-bad border-bad/30",
  accent: "bg-accent-soft text-accent-ink border-accent/40",
} as const;

export function Chip({ children, tone = "plain", icon: Icon, title }: { children: ReactNode; tone?: keyof typeof TONES; icon?: LucideIcon; title?: string }) {
  return (
    <span title={title} className={cx("inline-flex min-h-7 items-center gap-1.5 rounded-full border px-2.5 text-xs font-semibold whitespace-nowrap", TONES[tone])}>
      {Icon ? <Icon aria-hidden className="size-3.5" strokeWidth={2} /> : null}
      {children}
    </span>
  );
}

export function DemoTag({ show = true }: { show?: boolean }) {
  const { t } = useTranslation();
  return show ? <Chip title={t("common.syntheticHelp")}>{t("common.synthetic")}</Chip> : null;
}

const NOTICE = { info: Info, good: CircleCheck, warn: TriangleAlert, bad: CircleAlert } as const;

export function Notice({ tone = "info", title, children, action }: { tone?: keyof typeof NOTICE; title?: string; children?: ReactNode; action?: ReactNode }) {
  const Icon = NOTICE[tone];
  return (
    <div className={cx("flex flex-wrap items-start gap-x-3 gap-y-2 rounded-control border p-4", TONES[tone === "info" ? "plain" : tone])}>
      <Icon aria-hidden className="mt-1 size-5" strokeWidth={1.75} />
      <div className="min-w-0 flex-1 basis-56 text-text">
        {title ? <p className="font-semibold">{title}</p> : null}
        {children ? <div className="text-sm">{children}</div> : null}
      </div>
      {action}
    </div>
  );
}

/** An empty shelf in the shape of a niche: it says what will stand here and how to put it there. */
export function Empty({ title, body, action, compact }: { title: string; body?: ReactNode; action?: ReactNode; compact?: boolean }) {
  return (
    <div className={cx("flex flex-col items-center text-center", compact ? "gap-2 py-6" : "gap-3 py-12")}>
      {compact ? null : (
        <div aria-hidden className="relative mb-2 h-28 w-20 text-edge">
          <div className="arch absolute inset-0 bg-sunken" />
          <svg viewBox="0 0 132 236" preserveAspectRatio="none" className="absolute inset-0 size-full" fill="none" stroke="var(--accent)" strokeWidth="2.500" vectorEffect="non-scaling-stroke">
            <path d="M1 236V86C1 44 30 12 66 1c36 11 65 43 65 85v150" />
          </svg>
          <div className="absolute inset-x-4 bottom-0 h-7 rounded-t-xs bg-line" />
        </div>
      )}
      <p className="font-semibold">{title}</p>
      {body ? <div className="max-w-md text-sm text-muted">{body}</div> : null}
      {action ? <div className="mt-2 flex flex-wrap justify-center gap-3">{action}</div> : null}
    </div>
  );
}

export function useOnline(): boolean {
  return useSyncExternalStore(
    (listener) => {
      addEventListener("online", listener);
      addEventListener("offline", listener);
      return () => {
        removeEventListener("online", listener);
        removeEventListener("offline", listener);
      };
    },
    () => navigator.onLine,
  );
}

export function useErrorText(): (error: Error) => string {
  const { t } = useTranslation();
  const format = useFormat();
  return (error) => {
    if (!(error instanceof ApiError)) return t("common.error.body");
    if (error.status === 429) {
      const seconds = error.retryAfter ?? 60;
      const wait = seconds > 90 ? format.duration(Math.ceil(seconds / 60)) : t("common.unit.seconds", { count: seconds });
      return t("common.error.rate", { wait });
    }
    return error.status === 0 || !error.message ? t("common.error.network") : error.message;
  };
}

export function ErrorState({ error, onRetry, compact }: { error: Error; onRetry?: () => void; compact?: boolean }) {
  const { t } = useTranslation();
  const online = useOnline();
  const text = useErrorText();
  const missing = error instanceof ApiError && error.status === 404;
  const denied = error instanceof ApiError && error.status === 403;
  if (!online) return <Empty compact={compact ?? false} title={t("common.offline.title")} body={t("common.offline.body")} />;
  if (missing || denied) {
    const key = missing ? "missing" : "denied";
    return (
      <Empty
        compact={compact ?? false}
        title={t(`common.error.${key}`)}
        body={t(`common.error.${key}Body`)}
        action={<ButtonLink to="/" tone="quiet">{t("common.do.goHome")}</ButtonLink>}
      />
    );
  }
  return (
    <div role="alert">
      <Empty compact={compact ?? false} title={t("common.error.title")} body={text(error)} action={onRetry ? <Button onClick={onRetry}>{t("common.do.retry")}</Button> : undefined} />
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden className={cx("animate-pulse rounded-card bg-sunken calm:animate-none", className ?? "h-40")} />;
}

/** Loading, offline, failed and ready are the same decision on every screen, so they are made once here. */
export function Loaded<Data>({ query, skeleton, children, compact }: {
  query: UseQueryResult<Data, Error>; skeleton?: ReactNode; children: (data: Data) => ReactNode; compact?: boolean;
}) {
  const { t } = useTranslation();
  if (query.data !== undefined) return children(query.data);
  if (query.isError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} compact={compact ?? false} />;
  if (query.fetchStatus === "paused") return <Empty compact={compact ?? false} title={t("common.offline.title")} body={t("common.offline.body")} />;
  return (
    <div role="status" aria-busy="true">
      <span className="sr-only">{t("common.loading")}</span>
      {skeleton ?? <Skeleton />}
    </div>
  );
}

export function OfflineBanner() {
  const { t } = useTranslation();
  const online = useOnline();
  return (
    <div role="status" className="contents">
      {online ? null : (
        <div className="flex items-center justify-center gap-2 bg-warn-soft px-4 py-2 text-center text-sm font-semibold text-warn">
          <WifiOff aria-hidden className="size-4" /> {t("common.offline.banner")}
        </div>
      )}
    </div>
  );
}

export function Toasts() {
  const { t } = useTranslation();
  const items = useToasts();
  const text = useErrorText();
  return (
    <div role="status" aria-live="polite" className="pointer-events-none fixed inset-x-0 bottom-20 z-60 flex flex-col items-center gap-2 px-4 lg:bottom-6">
      {items.map((item) => (
        <div key={item.id} className="glass pointer-events-auto flex w-full max-w-md items-center gap-3 rounded-control py-1 ps-4 pe-1">
          {item.tone === "bad" ? <CircleAlert aria-hidden className="size-5 text-bad" /> : <CircleCheck aria-hidden className="size-5 text-good" />}
          <p className="min-w-0 flex-1 py-2 text-sm">{item.error ? text(item.error) : item.text}</p>
          {item.action ? (
            <Button tone="plain" size="sm" onClick={() => { item.action?.run(); toast.dismiss(item.id); }}>{item.action.label}</Button>
          ) : null}
          <IconButton icon={X} label={t("common.do.close")} onClick={() => toast.dismiss(item.id)} />
        </div>
      ))}
    </div>
  );
}
