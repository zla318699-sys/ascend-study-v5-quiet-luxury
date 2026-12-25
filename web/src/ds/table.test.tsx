import { render, screen, within } from "@testing-library/react";
import { expect, it } from "vitest";
import { Table } from "./table";

it("keeps its headers for screen readers whatever its shape", () => {
  render(
    <Table
      caption="طلاب الفصل" rowKey={(row) => row.id} rows={[{ id: "1", name: "منى", done: 3 }]}
      columns={[{ key: "name", label: "الاسم", lead: true, cell: (row) => row.name }, { key: "done", label: "متقن", num: true, cell: (row) => row.done }]}
    />,
  );
  const table = screen.getByRole("table", { name: "طلاب الفصل" });
  expect(within(table).getAllByRole("columnheader").map((cell) => cell.textContent)).toEqual(["الاسم", "متقن"]);
  expect(within(table).getByRole("rowheader")).toHaveTextContent("منى");
  expect(within(table).getByRole("cell")).toHaveTextContent("3");
});
