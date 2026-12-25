import { Fragment, type ReactNode } from "react";
import { cx } from "./cx";

/**
 * Arabic sentences carry Latin terms, paths and expressions. Each such run is isolated and kept left to right, so
 * "PC = PC + 1" or "C:\Users\Sara" never comes out rearranged. Plain numbers follow the sentence and stay as they are.
 */
const RUN = /[A-Za-z0-9_\\/#$%&*+\-=<>|~^:;.,'"“”()[\]{}@!?→×−][A-Za-z0-9_\\/#$%&*+\-=<>|~^:;.,'"“”()[\]{}@!?→×− ]*/g;
const NEEDS = /[A-Za-z]|\d\s*[+*/=<>×−→^]\s*\d|\d\s-\s\d|\d+[.:]\d+[.:]/;
const TAIL = /[\s.,;:!?]+$/;
/** Punctuation that closes the Arabic before it, as in "السويتشات. STP", belongs to the Arabic. */
const LEAD = /^(?:[.,;:!?)\]'"”]*\s)+/;

export type Piece = { text: string; ltr: boolean };

export function pieces(text: string): Piece[] {
  const parts: Piece[] = [];
  const push = (value: string, ltr: boolean) => {
    const last = parts.at(-1);
    if (!value) return;
    if (last && last.ltr === ltr && !ltr) last.text += value;
    else parts.push({ text: value, ltr });
  };
  let from = 0;
  for (const match of text.matchAll(RUN)) {
    push(text.slice(from, match.index), false);
    from = match.index + match[0].length;
    const lead = LEAD.exec(match[0])?.[0] ?? "";
    push(lead, false);
    let run = match[0].slice(lead.length);
    const negative = /^(\d+(?:\.\d+)?)-(?=[\s.,;:!?]|$)/.exec(run);
    if (negative && !NEEDS.test(run)) {
      push(`-${negative[1]}`, true);
      push(run.slice(negative[0].length), false);
      continue;
    }
    if (!NEEDS.test(run)) {
      push(run, false);
      continue;
    }
    let tail = TAIL.exec(run)?.[0] ?? "";
    run = run.slice(0, run.length - tail.length);
    const open = [...run].filter((c) => c === "(").length;
    const close = [...run].filter((c) => c === ")").length;
    if (close > open && run.endsWith(")")) {
      run = run.slice(0, -1);
      tail = `)${tail}`;
    } else if (open > close && run.startsWith("(")) {
      push("(", false);
      run = run.slice(1);
    }
    push(run, true);
    push(tail, false);
  }
  push(text.slice(from), false);
  return parts;
}

export function Mixed({ children }: { children: string }) {
  return pieces(children).map((piece, index) =>
    piece.ltr ? <bdi key={index} dir="ltr">{piece.text}</bdi> : <Fragment key={index}>{piece.text}</Fragment>,
  );
}

/** Study text: paragraphs, "- " lists, `code` and ``` blocks. Never HTML: everything is rendered as text. */
export function Prose({ text, className }: { text: string; className?: string }) {
  const blocks: ReactNode[] = [];
  for (const [index, part] of text.trim().split(/```(?:\w+)?\n?/).entries()) {
    if (index % 2) {
      blocks.push(<Code key={`c${index}`} code={part.replace(/\n$/, "")} />);
      continue;
    }
    let list: string[] = [];
    const flush = (key: string) => {
      if (list.length) blocks.push(<ul key={key} className="grid gap-1.5 ps-5 list-disc marker:text-accent-ink">{list.map((item, at) => <li key={at}><Inline text={item} /></li>)}</ul>);
      list = [];
    };
    for (const [row, line] of part.split("\n").entries()) {
      const item = /^\s*[-•]\s+(.*)$/.exec(line);
      if (item?.[1]) {
        list.push(item[1]);
        continue;
      }
      flush(`l${index}-${row}`);
      if (line.trim()) blocks.push(<p key={`p${index}-${row}`} dir="auto"><Inline text={line.trim()} /></p>);
    }
    flush(`l${index}-end`);
  }
  return <div className={cx("grid gap-3.5 max-w-[68ch] leading-[1.95]", className)}>{blocks}</div>;
}

function Inline({ text }: { text: string }) {
  return text.split("`").map((part, index) =>
    index % 2 ? <code key={index} dir="ltr" className="rounded-xs bg-sunken px-1.5 py-0.5">{part}</code> : <Mixed key={index}>{part}</Mixed>,
  );
}

const VB = /(?<comment>'.*$)|(?<string>"(?:[^"]|"")*")|(?<number>\b\d+(?:\.\d+)?\b)|(?<word>\b(?:Dim|As|Integer|String|Double|Boolean|If|Then|ElseIf|Else|End|For|To|Step|Next|While|Do|Loop|Until|Sub|Private|Public|Function|Return|And|Or|Not|Mod|True|False|Handles|Select|Case|SELECT|FROM|WHERE|JOIN|INNER|LEFT|ON|ORDER|BY|GROUP|INSERT|INTO|VALUES|UPDATE|SET|DELETE|BEGIN|COMMIT|ROLLBACK|AS|AND|OR|NOT|NULL|COUNT|SUM|AVG)\b)/gm;

export function Code({ code, current, className }: { code: string; current?: number | null; className?: string }) {
  return (
    <pre dir="ltr" tabIndex={0} className={cx("overflow-x-auto rounded-control border border-line bg-sunken py-3 text-sm leading-7", className)}>
      {code.split("\n").map((line, index) => (
        <span
          key={index}
          aria-current={current === index + 1 ? "step" : undefined}
          className={cx("block min-w-max px-4 border-s-3", current === index + 1 ? "border-accent bg-accent-soft" : "border-transparent")}
        >
          <span aria-hidden className="me-4 inline-block w-5 text-end text-muted select-none">{index + 1}</span>
          <Painted line={line} />
          {"\n"}
        </span>
      ))}
    </pre>
  );
}

function Painted({ line }: { line: string }) {
  const parts: ReactNode[] = [];
  let from = 0;
  for (const match of line.matchAll(VB)) {
    parts.push(line.slice(from, match.index));
    const group = match.groups ?? {};
    const tone = group.word ? "font-semibold text-action-ink" : group.comment ? "text-muted italic" : "text-accent-ink";
    parts.push(<span key={match.index} className={tone}>{match[0]}</span>);
    from = match.index + match[0].length;
  }
  parts.push(line.slice(from));
  return parts;
}
