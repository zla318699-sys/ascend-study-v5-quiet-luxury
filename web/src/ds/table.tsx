import type { ReactNode } from "react";
import { cx } from "./cx";

export interface Column<Row> {
  key: string;
  label: string;
  cell: (row: Row) => ReactNode;
  /** Numbers line up at the end of their column. */
  num?: boolean;
  /** The column that names the row. It is read first and leads the card on a phone. */
  lead?: boolean;
  /** The label is only for screen readers, for example over a column of buttons. */
  quiet?: boolean;
}

/**
 * A real table on a wide container, and one card per row on a narrow one. The markup stays a table in both, so screen
 * readers keep the headers.
 */
export function Table<Row>({ caption, columns, rows, rowKey, className }: {
  caption: string; columns: readonly Column<Row>[]; rows: readonly Row[]; rowKey: (row: Row) => string; className?: string;
}) {
  return (
    <div className={cx("@container", className)}>
      <table role="table" className="w-full border-collapse text-start">
        <caption className="sr-only">{caption}</caption>
        <thead role="rowgroup" className="hidden @2xl:table-header-group">
          <tr role="row" className="border-b-2 border-edge/40">
            {columns.map((column) => (
              <th key={column.key} role="columnheader" scope="col" className={cx("px-3 py-2.5 text-sm font-normal whitespace-nowrap text-muted first:ps-0 last:pe-0", column.num ? "text-end" : "text-start")}>
                <span className={column.quiet ? "sr-only" : undefined}>{column.label}</span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody role="rowgroup">
          {rows.map((row) => (
            <tr key={rowKey(row)} role="row" className="block border-b border-line py-3 @2xl:table-row @2xl:py-0">
              {columns.map((column) => {
                const Cell = column.lead ? "th" : "td";
                return (
                  <Cell
                    key={column.key} role={column.lead ? "rowheader" : "cell"} {...(column.lead && { scope: "row" as const })}
                    className={cx(
                      "flex min-h-9 items-center justify-between gap-5 py-0.5 font-normal @2xl:table-cell @2xl:px-3 @2xl:py-3 @2xl:align-middle @2xl:first:ps-0 @2xl:last:pe-0",
                      column.lead ? "text-start font-semibold" : "text-sm @2xl:text-base", column.num ? "num @2xl:text-end" : "@2xl:text-start",
                    )}
                  >
                    {column.lead || column.quiet ? null : <span aria-hidden className="shrink-0 text-muted @2xl:hidden">{column.label}</span>}
                    <span className="min-w-0">{column.cell(row)}</span>
                  </Cell>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
