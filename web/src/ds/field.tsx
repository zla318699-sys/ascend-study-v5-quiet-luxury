import { ChevronDown, Eye, EyeOff } from "lucide-react";
import { createContext, use, useId, useState, type ComponentProps, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { ApiError } from "@/api/client";
import type { Words } from "@/i18n";
import { cx } from "./cx";

interface Bound {
  id: string;
  describedBy: string | undefined;
  invalid: boolean;
}
const FieldContext = createContext<Bound | null>(null);
const box =
  "w-full min-h-12 rounded-control border bg-raised px-4 text-base text-text placeholder:text-muted/80 disabled:opacity-60 aria-invalid:border-bad border-edge/55 hover:border-edge";

interface FieldProps {
  label: string;
  hint?: ReactNode;
  error?: string | null | undefined;
  optional?: boolean;
  /** The label is read aloud but not drawn: only where the surrounding text already says it. */
  silent?: boolean;
  className?: string;
  children: ReactNode;
}

export function Field({ label, hint, error, optional, silent, className, children }: FieldProps) {
  const { t } = useTranslation();
  const id = useId();
  const hintId = `${id}h`;
  const errorId = `${id}e`;
  const describedBy = [error && errorId, hint && hintId].filter(Boolean).join(" ") || undefined;
  return (
    <div className={cx("grid gap-1.5", className)}>
      <label htmlFor={id} className={silent ? "sr-only" : "text-sm font-semibold"}>
        {label}
        {optional ? <span className="ms-2 text-xs font-normal text-muted">{t("common.optional")}</span> : null}
      </label>
      <FieldContext value={{ id, describedBy, invalid: Boolean(error) }}>{children}</FieldContext>
      {error ? (
        <p id={errorId} role="alert" className="text-sm text-bad">{error}</p>
      ) : null}
      {hint ? <div id={hintId} className="text-sm text-muted">{hint}</div> : null}
    </div>
  );
}

function useBound(): Record<string, unknown> {
  const bound = use(FieldContext);
  return bound ? { id: bound.id, "aria-describedby": bound.describedBy, "aria-invalid": bound.invalid || undefined } : {};
}

export function Input({ className, ...rest }: ComponentProps<"input">) {
  return <input dir="auto" {...useBound()} {...rest} className={cx(box, className)} />;
}

export function PasswordInput(props: Omit<ComponentProps<"input">, "type">) {
  const { t } = useTranslation();
  const [shown, setShown] = useState(false);
  const Icon = shown ? EyeOff : Eye;
  return (
    <div className="relative">
      <Input {...props} dir="ltr" type={shown ? "text" : "password"} className="pe-13 text-start rtl:text-end" />
      <button
        type="button"
        aria-pressed={shown}
        aria-label={shown ? t("common.do.hide") : t("common.do.show")}
        onClick={() => setShown(!shown)}
        className="tap absolute inset-y-0 end-0.5 grid place-items-center rounded-control text-muted hover:text-text"
      >
        <Icon aria-hidden className="size-5" strokeWidth={1.75} />
      </button>
    </div>
  );
}

export function Textarea({ className, rows = 4, ...rest }: ComponentProps<"textarea">) {
  return <textarea dir="auto" rows={rows} {...useBound()} {...rest} className={cx(box, "py-3 leading-relaxed field-sizing-content", className)} />;
}

export function Select({ className, children, dir, ...rest }: ComponentProps<"select">) {
  return (
    <div dir={dir} className="relative">
      <select {...useBound()} {...rest} className={cx(box, "appearance-none pe-11", className)}>{children}</select>
      <ChevronDown aria-hidden className="pointer-events-none absolute inset-y-0 end-3.5 my-auto size-5 text-muted" strokeWidth={1.75} />
    </div>
  );
}

export function Check({ children, className, ...rest }: Omit<ComponentProps<"input">, "type"> & { children: ReactNode }) {
  return (
    <label className={cx("flex min-h-11 items-center gap-3", className)}>
      <input type="checkbox" {...rest} className="size-5 shrink-0 accent-(--action)" />
      <span>{children}</span>
    </label>
  );
}

export function Switch({ label, hint, checked, onChange, disabled }: { label: string; hint?: string; checked: boolean; onChange: (value: boolean) => void; disabled?: boolean }) {
  const id = useId();
  return (
    <div className="flex min-h-11 items-center justify-between gap-6">
      <div>
        <span id={id} className="font-semibold">{label}</span>
        {hint ? <p id={`${id}h`} className="text-sm text-muted">{hint}</p> : null}
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        aria-labelledby={id}
        aria-describedby={hint ? `${id}h` : undefined}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className={cx("relative h-8 w-14 shrink-0 rounded-full border before:absolute before:-inset-2", checked ? "border-action bg-action" : "border-edge bg-sunken")}
      >
        <span
          aria-hidden
          className={cx(
            "absolute inset-y-0.75 size-6 rounded-full shadow-rest transition-[inset-inline-start] duration-(--normal)",
            checked ? "start-[calc(100%-1.7rem)] bg-on-action" : "start-0.75 bg-edge",
          )}
        />
      </button>
    </div>
  );
}

interface Option<Value extends string> {
  value: Value;
  label: string;
  hint?: string;
  icon?: ReactNode;
}

/** A choice among a few: native radios underneath, so arrows, focus and form semantics come for free. */
export function Choices<Value extends string>({
  legend, options, value, onChange, look = "row", silent, disabled,
}: {
  legend: string;
  options: readonly Option<Value>[];
  value: Value | null;
  onChange: (value: Value) => void;
  look?: "row" | "cards" | "stack";
  silent?: boolean;
  disabled?: boolean;
}) {
  const name = useId();
  return (
    <fieldset disabled={disabled} className="min-w-0">
      <legend className={silent ? "sr-only" : "mb-2 text-sm font-semibold"}>{legend}</legend>
      <div
        className={cx(
          look === "row" && "inline-flex max-w-full flex-wrap gap-1 rounded-control border border-line bg-sunken p-1",
          look === "cards" && "grid gap-3 xs:grid-cols-2 lg:grid-cols-3",
          look === "stack" && "grid gap-2.5",
        )}
      >
        {options.map((option) => {
          const chosen = option.value === value;
          return (
            <label
              key={option.value}
              className={cx(
                "relative flex min-h-11 cursor-pointer items-center gap-3 rounded-control has-focus-visible:outline-[2.5px] has-focus-visible:outline-offset-2 has-focus-visible:outline-focus",
                look === "row" && cx("px-4 text-sm font-semibold", chosen ? "bg-raised text-text shadow-rest" : "text-muted hover:text-text"),
                look !== "row" && cx("border bg-raised p-4", chosen ? "border-action shadow-[inset_0_0_0_1px_var(--action)]" : "border-line hover:border-edge"),
              )}
            >
              <input
                type="radio"
                name={name}
                value={option.value}
                checked={chosen}
                onChange={() => onChange(option.value)}
                className="absolute size-px opacity-0"
              />
              {option.icon}
              <span className="min-w-0">
                <span className={look === "row" ? undefined : "font-semibold"}>{option.label}</span>
                {option.hint ? <span className="mt-0.5 block text-sm font-normal text-muted">{option.hint}</span> : null}
              </span>
              {look !== "row" ? (
                <span aria-hidden className={cx("ms-auto grid size-5 shrink-0 place-items-center rounded-full border", chosen ? "border-action" : "border-edge/60")}>
                  {chosen ? <span className="size-2.5 rounded-full bg-action" /> : null}
                </span>
              ) : null}
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}

export function RangeInput({ label, value, min, max, step = 1, onChange, show, disabled }: {
  label: string; value: number; min: number; max: number; step?: number; onChange: (value: number) => void; show?: string; disabled?: boolean;
}) {
  const id = useId();
  return (
    <div className="grid gap-1">
      <div className="flex items-baseline justify-between gap-4">
        <label htmlFor={id} className="text-sm font-semibold">{label}</label>
        <output htmlFor={id} className="num text-sm text-muted">{show ?? value}</output>
      </div>
      <input
        id={id} type="range" min={min} max={max} step={step} value={value} disabled={disabled} aria-valuetext={show}
        onChange={(event) => onChange(Number(event.target.value))}
        className="h-11 w-full accent-(--action)"
      />
    </div>
  );
}

/** Turns the server's field codes into a sentence for the form. */
export function useFieldError(error: unknown): (...names: string[]) => string | undefined {
  const { t } = useTranslation();
  return (...names) => {
    if (!(error instanceof ApiError)) return undefined;
    const code = names.map((name) => error.field(name)).find(Boolean);
    if (!code) return undefined;
    const known = `common.field.${code as keyof Words["common"]["field"]}` as const;
    return t(known, { defaultValue: t("common.field.other") });
  };
}
