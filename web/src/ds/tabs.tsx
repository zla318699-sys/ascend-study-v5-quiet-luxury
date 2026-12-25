import { useId, useRef, type KeyboardEvent, type ReactNode } from "react";
import { cx } from "./cx";

interface Tab<Key extends string> {
  key: Key;
  label: string;
  count?: string | undefined;
}

export function Tabs<Key extends string>({ label, tabs, value, onChange, children }: {
  label: string; tabs: readonly Tab<Key>[]; value: Key; onChange: (key: Key) => void; children: ReactNode;
}) {
  const id = useId();
  const row = useRef<HTMLDivElement>(null);
  const move = (event: KeyboardEvent) => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    const at = tabs.findIndex((tab) => tab.key === value);
    let to: number;
    if (step) to = at + (document.documentElement.dir === "rtl" ? -step : step);
    else if (event.key === "Home") to = 0;
    else if (event.key === "End") to = tabs.length - 1;
    else return;
    event.preventDefault();
    const next = tabs[(to + tabs.length) % tabs.length];
    if (!next) return;
    onChange(next.key);
    row.current?.querySelector<HTMLElement>(`[data-key="${next.key}"]`)?.focus();
  };
  return (
    <div>
      <div ref={row} role="tablist" aria-label={label} onKeyDown={move} className="scroll-row gap-1 border-b border-line">
        {tabs.map((tab) => {
          const chosen = tab.key === value;
          return (
            <button
              key={tab.key}
              type="button"
              role="tab"
              id={`${id}-${tab.key}`}
              data-key={tab.key}
              aria-selected={chosen}
              aria-controls={`${id}-panel`}
              tabIndex={chosen ? 0 : -1}
              onClick={() => onChange(tab.key)}
              className={cx(
                "tap relative px-4 text-sm font-semibold whitespace-nowrap after:absolute after:inset-x-3 after:-bottom-px after:h-0.75 after:rounded-full",
                chosen ? "text-text after:bg-accent" : "text-muted hover:text-text",
              )}
            >
              {tab.label}
              {tab.count ? <span className="num ms-2 text-xs font-normal text-muted">{tab.count}</span> : null}
            </button>
          );
        })}
      </div>
      <div role="tabpanel" id={`${id}-panel`} aria-labelledby={`${id}-${value}`} tabIndex={-1} className="pt-6">{children}</div>
    </div>
  );
}
