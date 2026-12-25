import { Check, KeyRound, Link2, X } from "lucide-react";
import { useId, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { Schemas } from "@/api/client";
import { cx } from "@/ds/cx";
import { Mixed } from "@/ds/mixed";
import { Transport, transportKeys, usePlayer } from "@/ds/transport";
import { Wired, type Wire } from "./links";

export type FigureData = NonNullable<Schemas["ConceptDetail"]["visual"]>;
type Of<Kind extends FigureData["kind"]> = Extract<FigureData, { kind: Kind }>;
type Light = "rest" | "now" | "seen" | "later";
type Tone = Schemas["FlowNode"]["tone"];
/** What the current step says about one part. */
type Lit = (id: string) => Light;

/**
 * One idea, drawn. The server sends parts and steps; the same steps drive the picture, the caption and the written
 * version below it, so none of them can say something different.
 */
export function Figure({ figure, start = 0, bare }: { figure: FigureData; start?: number; bare?: boolean }) {
  const { t } = useTranslation();
  const id = useId();
  const player = usePlayer(figure.steps.length, (at) => 1500 + (figure.steps[at - 1]?.say.length ?? 40) * 48, start);
  const { at } = player;
  const lit: Lit = (part) => {
    if (at === 0) return "rest";
    if (figure.steps[at - 1]?.focus.includes(part)) return "now";
    return figure.steps.slice(0, at).some((step) => step.focus.includes(part)) ? "seen" : "later";
  };
  return (
    <figure aria-labelledby={id} onKeyDown={transportKeys(player)} tabIndex={0} className={cx("min-w-0 rounded-card", !bare && "paper p-4 sm:p-6")}>
      <figcaption id={id} className="mb-4 font-semibold"><Mixed>{figure.title}</Mixed></figcaption>
      <div className="@container py-1"><Drawing figure={figure} lit={lit} /></div>
      <p aria-live="polite" className="mt-5 min-h-14 border-s-3 border-accent ps-4 leading-relaxed">
        <Mixed>{figure.steps[at - 1]?.say ?? t("figure.start")}</Mixed>
      </p>
      <Transport player={player} name={figure.title} className="mt-2" />
      <details className="mt-1">
        <summary className="tap inline-flex cursor-pointer items-center text-sm font-semibold text-action-ink">{t("figure.written")}</summary>
        <ol className="grid list-decimal gap-1.5 ps-6 pt-1 text-sm marker:text-accent-ink">
          {figure.steps.map((step, index) => <li key={index} aria-current={index + 1 === at ? "step" : undefined}><Mixed>{step.say}</Mixed></li>)}
        </ol>
      </details>
    </figure>
  );
}

function Drawing({ figure, lit }: { figure: FigureData; lit: Lit }) {
  switch (figure.kind) {
    case "flow": return <Flow figure={figure} lit={lit} />;
    case "frame": return <Frame figure={figure} lit={lit} />;
    case "compare": return <Compare figure={figure} lit={lit} />;
    case "entities": return <Entities figure={figure} lit={lit} />;
    case "layers": return <Layers figure={figure} lit={lit} />;
    case "timeline": return <Timeline figure={figure} lit={lit} />;
    case "tree": return <Tree figure={figure} lit={lit} />;
  }
}

const STATE: Record<Light, string> = {
  rest: "border-edge/45 bg-raised shadow-rest",
  seen: "border-edge/45 bg-raised shadow-rest",
  now: "border-accent bg-accent-soft shadow-lift ring-2 ring-accent -translate-y-0.5",
  later: "border-dashed border-edge/50 bg-surface text-muted",
};
const TONE: Record<NonNullable<Tone>, string> = { plain: "", key: "border-b-3 border-b-accent", good: "border-b-3 border-b-good", bad: "border-b-3 border-b-bad" };

function Box({ id, light, tone = "plain", children, className, style }: {
  id: string; light: Light; tone?: Tone; children: ReactNode; className?: string; style?: React.CSSProperties;
}) {
  return (
    <div data-part={id} className={cx("rounded-control border px-3 py-2 transition-[translate,background-color,border-color,box-shadow] duration-(--normal)", STATE[light], TONE[tone], className)} style={style}>
      {children}
    </div>
  );
}

const wire = (lit: Lit, link: Schemas["Link"]): Wire => {
  const [a, b] = [lit(link.source), lit(link.target)];
  return { from: link.source, to: link.target, label: link.label ?? null, tone: a === "now" && b === "now" ? "now" : a === "later" || b === "later" ? "later" : "seen" };
};

/** The more columns, the wider the container must be before they stand side by side. */
const gridFor = (columns: number, links: readonly Schemas["Link"][]) =>
  cx("flow-grid", columns <= 3 ? "flow-few" : columns === 4 ? "flow-some" : "flow-many", links.some((link) => link.label) && "flow-labels");

/** Runs along the reading direction when there is room and downwards when there is not. */
function Flow({ figure, lit }: { figure: Of<"flow">; lit: Lit }) {
  const columns = [...new Set(figure.nodes.map((node) => node.column))].sort((a, b) => a - b);
  const rows = [...new Set(figure.nodes.map((node) => node.row))].sort((a, b) => a - b);
  return (
    <Wired
      wires={figure.links.map((link) => wire(lit, link))}
      className={gridFor(columns.length, figure.links)}
    >
      {figure.nodes.map((node) => (
        <Box
          key={node.id} id={node.id} light={lit(node.id)} {...(node.tone && { tone: node.tone })}
          className="flow-node text-center text-sm"
          style={{ "--c": columns.indexOf(node.column) + 1, "--r": rows.indexOf(node.row) + 1 } as React.CSSProperties}
        >
          <span className="flex items-center justify-center gap-1.5 font-semibold">
            {node.tone === "good" ? <Check aria-hidden className="size-4 text-good" /> : null}
            {node.tone === "bad" ? <X aria-hidden className="size-4 text-bad" /> : null}
            <span><Mixed>{node.label}</Mixed></span>
          </span>
          {node.note ? <span className="block text-xs text-muted"><Mixed>{node.note}</Mixed></span> : null}
        </Box>
      ))}
    </Wired>
  );
}

/** Fields of a message in their true order, each as wide as its share. */
function Frame({ figure, lit }: { figure: Of<"frame">; lit: Lit }) {
  return (
    <ol className="flex flex-col gap-1 @2xl:flex-row">
      {figure.parts.map((part) => (
        <li key={part.id} className="flex min-w-0" style={{ flexGrow: part.weight, flexBasis: `${part.weight * 2.6}rem` }}>
          <Box id={part.id} light={lit(part.id)} className="w-full">
            <span className="flex items-baseline justify-between gap-2 @2xl:block">
              <span className="block font-semibold"><Mixed>{part.label}</Mixed></span>
              <span className="num block text-sm text-accent-ink"><Mixed>{part.size}</Mixed></span>
            </span>
            <span className="mt-1 block text-sm text-muted"><Mixed>{part.note}</Mixed></span>
          </Box>
        </li>
      ))}
    </ol>
  );
}

function Compare({ figure, lit }: { figure: Of<"compare">; lit: Lit }) {
  const row: Record<Light, string> = { rest: "", seen: "", now: "bg-accent-soft", later: "text-muted" };
  return (
    <table className="w-full border-collapse text-sm">
      <thead className="hidden @xl:table-header-group">
        <tr className="border-b-2 border-edge/50">
          <td />
          {figure.columns.map((column) => <th key={column} scope="col" className="px-4 py-2.5 text-start font-semibold"><Mixed>{column}</Mixed></th>)}
        </tr>
      </thead>
      <tbody>
        {figure.rows.map((item) => {
          const light = lit(item.id);
          return (
            <tr key={item.id} data-part={item.id} className={cx("block border-b border-line transition-colors duration-(--normal) @xl:table-row", row[light])}>
              <th scope="row" className={cx("block border-s-4 px-4 pt-3 text-start font-semibold @xl:table-cell @xl:py-3.5", light === "now" ? "border-accent" : "border-transparent")}><Mixed>{item.label}</Mixed></th>
              {item.cells.map((cell, index) => (
                <td key={index} className="flex justify-between gap-4 px-4 py-1.5 last:pb-3 @xl:table-cell @xl:py-3.5">
                  <span aria-hidden className="text-muted @xl:hidden"><Mixed>{figure.columns[index] ?? ""}</Mixed></span>
                  <span><Mixed>{cell}</Mixed></span>
                </td>
              ))}
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function Entities({ figure, lit }: { figure: Of<"entities">; lit: Lit }) {
  const { t } = useTranslation();
  return (
    <Wired wires={figure.links.map((link) => wire(lit, link))} className={gridFor(new Set(figure.entities.map((entity) => entity.column)).size, figure.links)}>
      {figure.entities.map((entity) => (
        <Box key={entity.id} id={entity.id} light={lit(entity.id)} className="flow-node p-0! text-sm" style={{ "--c": entity.column + 1, "--r": entity.row + 1 } as React.CSSProperties}>
          <p dir="ltr" className="border-b border-line px-3 py-2 font-mono font-semibold">{entity.label}</p>
          <ul dir="ltr" className="px-3 py-1.5">
            {entity.fields.map((field) => (
              <li key={field.name} className="flex items-center gap-2 py-1 font-mono text-xs">
                {field.key === "primary" || field.key === "both" ? <KeyRound aria-label={t("figure.primary")} className="size-3.5 text-accent-ink" /> : null}
                {field.key === "foreign" || field.key === "both" ? <Link2 aria-label={t("figure.foreign")} className="size-3.5 text-action-ink" /> : null}
                {field.key ? null : <span aria-hidden className="size-3.5" />}
                {field.name}
              </li>
            ))}
          </ul>
        </Box>
      ))}
    </Wired>
  );
}

/** Widens downwards: the top is the smallest, fastest or strongest. */
function Layers({ figure, lit }: { figure: Of<"layers">; lit: Lit }) {
  const last = Math.max(1, figure.items.length - 1);
  return (
    <ol className="grid justify-items-center gap-1.5">
      {figure.items.map((item, index) => (
        <li key={item.id} className="w-full @lg:w-(--w)" style={{ "--w": `${54 + (46 * index) / last}%` } as React.CSSProperties}>
          <Box id={item.id} light={lit(item.id)} className="text-center">
            <span className="block font-semibold"><Mixed>{item.label}</Mixed></span>
            <span className="block text-sm text-muted"><Mixed>{item.note}</Mixed></span>
          </Box>
        </li>
      ))}
    </ol>
  );
}

function Timeline({ figure, lit }: { figure: Of<"timeline">; lit: Lit }) {
  return (
    <ol className="flex flex-col @3xl:flex-row">
      {figure.items.map((item, index) => {
        const light = lit(item.id);
        return (
          <li key={item.id} data-part={item.id} className="relative flex min-w-0 flex-1 gap-4 pb-5 last:pb-0 @3xl:block @3xl:px-1.5 @3xl:pb-0 @3xl:text-center">
            {index < figure.items.length - 1 ? (
              <span aria-hidden className={cx("absolute start-3.5 top-8 bottom-0 w-0.5 @3xl:start-1/2 @3xl:top-3.5 @3xl:bottom-auto @3xl:h-0.5 @3xl:w-full", light === "later" ? "bg-line" : "bg-edge/60")} />
            ) : null}
            <span
              aria-hidden
              className={cx(
                "num relative z-1 grid size-7.5 shrink-0 place-items-center rounded-full border-2 text-xs font-semibold @3xl:mx-auto @3xl:mb-2",
                light === "now" ? "lit border-accent bg-accent text-on-accent" : light === "later" ? "border-dashed border-edge/60 bg-surface text-muted" : "border-edge bg-raised",
              )}
            >
              {index + 1}
            </span>
            <span className={cx("block min-w-0 rounded-control px-2 py-1", light === "now" && "bg-accent-soft", light === "later" && "text-muted")}>
              <span className="block text-sm font-semibold"><Mixed>{item.label}</Mixed></span>
              <span className="block text-xs text-muted"><Mixed>{item.note}</Mixed></span>
            </span>
          </li>
        );
      })}
    </ol>
  );
}

function Tree({ figure, lit }: { figure: Of<"tree">; lit: Lit }) {
  const branch = (parent: string | null): ReactNode => {
    const items = figure.items.filter((item) => (item.parent ?? null) === parent);
    if (!items.length) return null;
    return (
      <ul className={parent ? "tree-branch" : undefined}>
        {items.map((item) => (
          <li key={item.id} className={parent ? "tree-leaf" : undefined}>
            <Box id={item.id} light={lit(item.id)} {...(item.tone && { tone: item.tone })} className="inline-flex items-baseline gap-3 text-sm">
              <span dir="auto" className="font-semibold"><Mixed>{item.label}</Mixed></span>
              {item.note ? <span className="text-xs text-muted"><Mixed>{item.note}</Mixed></span> : null}
            </Box>
            {branch(item.id)}
          </li>
        ))}
      </ul>
    );
  };
  return <div className="overflow-x-auto pb-1">{branch(null)}</div>;
}
