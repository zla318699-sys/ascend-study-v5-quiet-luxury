import { LoaderCircle, type LucideIcon } from "lucide-react";
import type { ComponentProps, ReactNode } from "react";
import { Link, type LinkProps } from "react-router";
import { isCalm } from "@/app/appearance";
import { cx } from "./cx";

type Tone = "primary" | "quiet" | "plain" | "danger" | "lit";
type Size = "md" | "lg" | "sm";

const base =
  "tap inline-flex items-center justify-center gap-2 rounded-control font-semibold no-underline select-none disabled:opacity-55 aria-disabled:opacity-55 active:translate-y-px";
const tones: Record<Tone, string> = {
  primary: "bg-action text-on-action shadow-rest hover:shadow-lift hover:brightness-110",
  lit: "bg-accent text-on-accent lit hover:brightness-105",
  quiet: "border border-edge/45 bg-raised text-text hover:border-edge hover:bg-surface",
  plain: "text-action-ink hover:bg-action-soft",
  danger: "border border-bad/45 bg-bad-soft text-bad hover:border-bad",
};
const sizes: Record<Size, string> = { sm: "shrink-0 px-3 text-sm whitespace-nowrap", md: "px-5 text-sm", lg: "min-h-13 px-7 text-base" };

export interface Look {
  tone?: Tone;
  size?: Size;
  icon?: LucideIcon;
  /** Icons that point along the reading direction turn around with it. */
  flip?: boolean;
  after?: LucideIcon;
}

export function buttonClass({ tone = "quiet", size = "md" }: Look = {}, extra?: string): string {
  return cx(base, tones[tone], sizes[size], extra);
}

function Inside({ icon: Icon, after: After, flip, children, busy }: Look & { children?: ReactNode; busy?: boolean }) {
  return (
    <>
      {busy ? <LoaderCircle aria-hidden className="size-4.5 animate-spin calm:animate-none" /> : null}
      {Icon && !busy ? <Icon aria-hidden className={cx("size-4.5", flip && "rtl:-scale-x-100")} strokeWidth={1.75} /> : null}
      {children}
      {After ? <After aria-hidden className={cx("size-4.5", flip && "rtl:-scale-x-100")} strokeWidth={1.75} /> : null}
    </>
  );
}

export function Button({
  tone, size, icon, after, flip, busy = false, className, children, disabled, type = "button", ...rest
}: Look & { busy?: boolean } & ComponentProps<"button">) {
  const look: Look = { ...(tone && { tone }), ...(size && { size }) };
  return (
    <button {...rest} type={type} disabled={disabled || busy} aria-busy={busy || undefined} className={buttonClass(look, className)}>
      <Inside {...(icon && { icon })} {...(after && { after })} {...(flip && { flip })} busy={busy}>{children}</Inside>
    </button>
  );
}

/** Every in-app link: it carries the shared-element transition unless the learner asked for stillness. */
export function Go({ className, ...rest }: LinkProps) {
  return <Link viewTransition={!isCalm()} {...rest} {...(className && { className })} />;
}

export function ButtonLink({ tone, size, icon, after, flip, className, children, ...rest }: Look & LinkProps & { className?: string; children?: ReactNode }) {
  const look: Look = { ...(tone && { tone }), ...(size && { size }) };
  return (
    <Go {...rest} className={buttonClass(look, className)}>
      <Inside {...(icon && { icon })} {...(after && { after })} {...(flip && { flip })}>{children}</Inside>
    </Go>
  );
}

export function IconButton({
  icon: Icon, label, className, flip, pressed, ...rest
}: { icon: LucideIcon; label: string; flip?: boolean; pressed?: boolean } & Omit<ComponentProps<"button">, "children">) {
  return (
    <button
      type="button"
      {...rest}
      aria-label={label}
      title={label}
      aria-pressed={pressed}
      className={cx(
        "tap inline-grid place-items-center rounded-control text-muted hover:bg-action-soft hover:text-text disabled:opacity-45",
        pressed && "bg-action-soft text-action-ink",
        className,
      )}
    >
      <Icon aria-hidden className={cx("size-5", flip && "rtl:-scale-x-100")} strokeWidth={1.75} />
    </button>
  );
}
