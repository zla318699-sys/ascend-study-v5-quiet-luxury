import { useMutation } from "@tanstack/react-query";
import { ArrowDown, ArrowUp, GripVertical, Play } from "lucide-react";
import { Fragment, useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { api, ok, type Schemas } from "@/api/client";
import { Button, IconButton } from "@/ds/button";
import { cx } from "@/ds/cx";
import { Choices, Field, Input, Select, Textarea } from "@/ds/field";
import { useErrorText } from "@/ds/layout";
import { Code, Mixed } from "@/ds/mixed";

export type Question = Schemas["QuestionView"];
export type Answer = Schemas["PracticeAnswer"]["answer"];
type Payload = Question["payload"];
type Of<Kind extends NonNullable<Payload["kind"]>> = Extract<Payload, { kind?: Kind }>;
type Given<Kind extends NonNullable<Answer["kind"]>> = Extract<Answer, { kind?: Kind }>;

const words = (text: string) => text.trim().split(/\s+/).filter(Boolean).length;

/** Is there enough here to grade? "I don't know" is always complete. */
export function isComplete(payload: Payload, answer: Answer | null): boolean {
  if (!answer) return false;
  switch (answer.kind) {
    case "mcq": return answer.option_ids.length > 0;
    case "cloze": return payload.kind === "cloze" && payload.blanks.every((id) => String((answer.blanks as Record<string, string>)[id] ?? "").trim());
    case "matching": return payload.kind === "matching" && payload.left.every((item) => (answer.pairs as Record<string, string>)[item.id]);
    case "code_trace": return payload.kind === "code_trace" && payload.fields.every((item) => String((answer.fields as Record<string, string>)[item.id] ?? "").trim());
    case "short": return words(answer.text) > 0;
    case "sql": return answer.sql.trim().length > 0;
    default: return true;
  }
}

/** Ordering starts from the order on screen, so an untouched list is already an answer. */
export function firstAnswer(payload: Payload): Answer | null {
  return payload.kind === "ordering" ? { kind: "ordering", order: payload.items.map((item) => item.id) } : null;
}

interface Props<Kind extends NonNullable<Payload["kind"]>, Value = Answer> {
  payload: Of<Kind>;
  value: Value | null;
  onChange: (answer: Answer) => void;
  disabled?: boolean | undefined;
}

export function AnswerInput({ question, value, onChange, disabled }: { question: Question; value: Answer | null; onChange: (answer: Answer) => void; disabled?: boolean }) {
  const { payload } = question;
  const shared = { onChange, disabled };
  const given = value?.kind === payload.kind ? value : null;
  switch (payload.kind) {
    case "mcq": return <Mcq payload={payload} value={given as Given<"mcq"> | null} {...shared} />;
    case "simulation": return <Prediction payload={payload} value={given as Given<"simulation"> | null} {...shared} />;
    case "true_false": return <TrueFalse payload={payload} value={given as Given<"true_false"> | null} {...shared} />;
    case "cloze": return <Cloze payload={payload} value={given as Given<"cloze"> | null} {...shared} />;
    case "ordering": return <Ordering payload={payload} value={given as Given<"ordering"> | null} {...shared} />;
    case "matching": return <Matching payload={payload} value={given as Given<"matching"> | null} {...shared} />;
    case "short": return <Short payload={payload} value={given as Given<"short"> | null} {...shared} />;
    case "code_trace": return <Trace payload={payload} value={given as Given<"code_trace"> | null} {...shared} />;
    case "sql": return <Sql payload={payload} value={given as Given<"sql"> | null} {...shared} />;
    default: return null;
  }
}

function Mcq({ payload, value, onChange, disabled }: Props<"mcq", Given<"mcq">>) {
  const { t } = useTranslation();
  const name = useId();
  const chosen = value?.option_ids ?? [];
  const many = payload.multiple ?? false;
  return (
    <fieldset disabled={disabled}>
      <legend className="mb-3 text-sm text-muted">{many ? t("question.help.many") : t("question.help.mcq")}</legend>
      <div className="grid gap-2.5">
        {payload.options.map((option) => {
          const on = chosen.includes(option.id);
          return (
            <label
              key={option.id}
              className={cx(
                "flex min-h-13 cursor-pointer items-center gap-3.5 rounded-control border bg-raised px-4 py-3 has-focus-visible:outline-[2.5px] has-focus-visible:outline-offset-2 has-focus-visible:outline-focus",
                on ? "border-action bg-action-soft shadow-[inset_0_0_0_1px_var(--action)]" : "border-line hover:border-edge",
              )}
            >
              <input
                type={many ? "checkbox" : "radio"}
                name={name}
                checked={on}
                onChange={() => onChange({ kind: "mcq", option_ids: many ? (on ? chosen.filter((id) => id !== option.id) : [...chosen, option.id]) : [option.id] })}
                className="size-5 shrink-0 accent-(--action)"
              />
              <span dir="auto" className="min-w-0"><Mixed>{option.text}</Mixed></span>
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}

function Prediction({ payload, value, onChange, disabled }: Props<"simulation", Given<"simulation">>) {
  const { t } = useTranslation();
  return (
    <div>
      <p className="mb-3 text-sm text-muted">{t("question.help.simulation")}</p>
      <Choices
        silent look="stack" legend={t("question.kind.simulation")} disabled={disabled ?? false} value={value?.option_id ?? null}
        options={payload.options.map((option) => ({ value: option.id, label: option.text }))}
        onChange={(option_id) => onChange({ kind: "simulation", option_id })}
      />
    </div>
  );
}

function TrueFalse({ value, onChange, disabled }: Props<"true_false", Given<"true_false">>) {
  const { t } = useTranslation();
  const [reason, setReason] = useState(value?.justification ?? "");
  return (
    <div className="grid gap-5">
      <div>
        <p className="mb-3 text-sm text-muted">{t("question.help.true_false")}</p>
        <Choices
          silent look="cards" legend={t("question.kind.true_false")} disabled={disabled ?? false} value={value ? (value.value ? "yes" : "no") : null}
          options={[{ value: "yes", label: t("question.yes") }, { value: "no", label: t("question.no") }]}
          onChange={(pick) => onChange({ kind: "true_false", value: pick === "yes", justification: reason })}
        />
      </div>
      <Field label={t("question.because")} hint={t("question.becauseHint")}>
        <Textarea
          rows={2} maxLength={1000} value={reason} disabled={disabled}
          onChange={(event) => {
            setReason(event.target.value);
            if (value) onChange({ ...value, justification: event.target.value });
          }}
        />
      </Field>
    </div>
  );
}

function Cloze({ payload, value, onChange, disabled }: Props<"cloze", Given<"cloze">>) {
  const { t } = useTranslation();
  const blanks = (value?.blanks ?? {}) as Record<string, string>;
  return (
    <fieldset disabled={disabled}>
      <legend className="mb-3 text-sm text-muted">{t("question.help.cloze")}</legend>
      <p dir="auto" className="rounded-control border border-line bg-raised px-5 py-4 text-lg leading-[2.9]">
        {payload.text.split(/\[\[([\w-]+)\]\]/).map((part, index) =>
          index % 2 ? (
            <input
              key={part}
              dir="auto" autoComplete="off" autoCapitalize="none" spellCheck={false} maxLength={300}
              aria-label={t("question.blank", { number: payload.blanks.indexOf(part) + 1 })}
              value={blanks[part] ?? ""}
              onChange={(event) => onChange({ kind: "cloze", blanks: { ...blanks, [part]: event.target.value } })}
              className="mx-1.5 min-h-11 w-40 max-w-full rounded-xs border-b-2 border-action bg-action-soft px-3 text-center text-base outline-offset-2"
            />
          ) : (
            <Fragment key={index}><Mixed>{part}</Mixed></Fragment>
          ),
        )}
      </p>
    </fieldset>
  );
}

function Ordering({ payload, value, onChange, disabled }: Props<"ordering", Given<"ordering">>) {
  const { t } = useTranslation();
  const [held, setHeld] = useState<string | null>(null);
  const [said, setSaid] = useState("");
  const order = value?.order ?? payload.items.map((item) => item.id);
  const text = (id: string) => payload.items.find((item) => item.id === id)?.text ?? "";
  const move = (id: string, to: number) => {
    const rest = order.filter((item) => item !== id);
    rest.splice(to, 0, id);
    onChange({ kind: "ordering", order: rest });
    setSaid(t("question.place", { item: text(id), place: to + 1, total: order.length }));
  };
  return (
    <div>
      <p className="mb-3 text-sm text-muted">{t("question.help.ordering")}</p>
      <ol className="grid gap-2">
        {order.map((id, index) => (
          <li
            key={id}
            draggable={!disabled}
            onDragStart={(event) => { setHeld(id); event.dataTransfer.effectAllowed = "move"; }}
            onDragEnd={() => setHeld(null)}
            onDragOver={(event) => {
              if (!held) return;
              event.preventDefault();
              if (held !== id) move(held, index);
            }}
            className={cx("flex min-h-13 items-center gap-2 rounded-control border bg-raised ps-3", held === id ? "border-action bg-action-soft" : "border-line")}
          >
            <GripVertical aria-hidden className="size-5 cursor-grab text-muted" strokeWidth={1.75} />
            <span className="num w-5 text-sm text-accent-ink">{index + 1}</span>
            <span dir="auto" className="min-w-0 flex-1 py-2"><Mixed>{text(id)}</Mixed></span>
            <IconButton icon={ArrowUp} label={t("question.up", { item: text(id) })} disabled={Boolean(disabled) || index === 0} onClick={() => move(id, index - 1)} />
            <IconButton icon={ArrowDown} label={t("question.down", { item: text(id) })} disabled={Boolean(disabled) || index === order.length - 1} onClick={() => move(id, index + 1)} />
          </li>
        ))}
      </ol>
      <p role="status" className="sr-only">{said}</p>
    </div>
  );
}

function Matching({ payload, value, onChange, disabled }: Props<"matching", Given<"matching">>) {
  const { t } = useTranslation();
  const pairs = (value?.pairs ?? {}) as Record<string, string>;
  return (
    <fieldset disabled={disabled}>
      <legend className="mb-3 text-sm text-muted">{t("question.help.matching")}</legend>
      <div className="grid gap-3">
        {payload.left.map((item) => (
          <div key={item.id} className="grid items-center gap-x-4 gap-y-1.5 rounded-control border border-line bg-raised p-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
            <span id={`m-${item.id}`} dir="auto" className="font-semibold"><Mixed>{item.text}</Mixed></span>
            <Select
              aria-labelledby={`m-${item.id}`}
              value={pairs[item.id] ?? ""}
              onChange={(event) => onChange({ kind: "matching", pairs: { ...pairs, [item.id]: event.target.value } })}
            >
              <option value="" disabled>{t("question.choose")}</option>
              {payload.right.map((option) => <option key={option.id} value={option.id}>{option.text}</option>)}
            </Select>
          </div>
        ))}
      </div>
    </fieldset>
  );
}

function Short({ payload, value, onChange, disabled }: Props<"short", Given<"short">>) {
  const { t } = useTranslation();
  const text = value?.text ?? "";
  return (
    <Field label={t("question.write")} hint={<span className="num">{t("question.words", { words: words(text), min: payload.min_words ?? 6 })}</span>}>
      <Textarea rows={5} maxLength={4000} value={text} disabled={disabled} onChange={(event) => onChange({ kind: "short", text: event.target.value })} />
    </Field>
  );
}

function Trace({ payload, value, onChange, disabled }: Props<"code_trace", Given<"code_trace">>) {
  const { t } = useTranslation();
  const fields = (value?.fields ?? {}) as Record<string, string>;
  return (
    <div className="grid gap-4">
      <p className="text-sm text-muted">{t("question.help.code_trace")}</p>
      <Code code={payload.code} />
      <div className="grid gap-4 sm:grid-cols-2">
        {payload.fields.map((item) => (
          <Field key={item.id} label={item.text}>
            <Input
              dir="ltr" autoComplete="off" autoCapitalize="none" spellCheck={false} maxLength={300} disabled={disabled} className="font-mono"
              value={fields[item.id] ?? ""}
              onChange={(event) => onChange({ kind: "code_trace", fields: { ...fields, [item.id]: event.target.value } })}
            />
          </Field>
        ))}
      </div>
    </div>
  );
}

/** What each practice database holds. The rows themselves come from the server, which runs every query. */
const TABLES: Record<string, Record<string, string[]>> = {
  academy: {
    departments: ["id", "name"],
    students: ["id", "name", "grade", "department_id"],
    courses: ["id", "title", "hours"],
    enrollments: ["student_id", "course_id", "score"],
  },
};

export function SqlTables({ dataset }: { dataset: string }) {
  const { t } = useTranslation();
  return (
    <section>
      <h3 className="mb-2 text-sm text-muted">{t("question.tables")}</h3>
      <ul dir="ltr" className="flex flex-wrap gap-2 text-sm">
        {Object.entries(TABLES[dataset] ?? {}).map(([table, columns]) => (
          <li key={table} className="rounded-control border border-line bg-sunken px-3 py-2 font-mono">
            <span className="font-semibold">{table}</span> <span className="text-muted">({columns.join(", ")})</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function SqlResult({ table }: { table: Schemas["SqlTable"] }) {
  const { t } = useTranslation();
  return (
    <div>
      <p className="mb-1.5 text-sm text-muted">{t("question.rows", { count: table.rows.length })} {table.truncated ? t("question.cut") : null}</p>
      <div tabIndex={0} className="max-h-72 overflow-auto rounded-control border border-line">
        <table dir="ltr" className="w-full border-collapse font-mono text-sm">
          <thead className="sticky top-0 bg-sunken">
            <tr>{table.columns.map((column, index) => <th key={index} scope="col" className="px-3 py-2 text-start font-semibold">{column}</th>)}</tr>
          </thead>
          <tbody>
            {table.rows.map((row, index) => (
              <tr key={index} className="border-t border-line">
                {row.map((cell, at) => <td key={at} className="px-3 py-1.5">{cell === null ? <span className="text-muted">NULL</span> : String(cell)}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function Sql({ payload, value, onChange, disabled }: Props<"sql", Given<"sql">>) {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const sql = value?.sql ?? "";
  const preview = useMutation({
    mutationFn: () => ok(api.POST("/api/v1/questions/sql-preview", { body: { dataset: payload.dataset, sql } })),
    meta: { quiet: true, keep: true },
  });
  return (
    <div className="grid gap-4">
      <SqlTables dataset={payload.dataset} />
      <Field label={t("question.query")} hint={t("question.help.sql")} error={preview.error ? errorText(preview.error) : undefined}>
        <Textarea
          dir="ltr" rows={4} maxLength={2000} spellCheck={false} autoCapitalize="none" disabled={disabled} className="font-mono text-sm"
          placeholder="SELECT name FROM students WHERE grade = 2;"
          value={sql}
          onChange={(event) => onChange({ kind: "sql", sql: event.target.value })}
        />
      </Field>
      <div><Button icon={Play} busy={preview.isPending} disabled={!sql.trim() || disabled} onClick={() => preview.mutate()}>{t("question.run")}</Button></div>
      {preview.data ? <SqlResult table={preview.data} /> : null}
    </div>
  );
}
