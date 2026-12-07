import { DataTable } from "@bop/ui/components/data-table";
import type { DataTableColumn } from "@bop/ui/components/data-table";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

interface Vendor {
  name: string;
  bills: number;
}

const columns: DataTableColumn<Vendor>[] = [
  { accessorKey: "name", header: "Vendor" },
  { accessorKey: "bills", header: "Bills" },
  { id: "note", header: "Note", cell: () => "—", enableSorting: false },
];

const data: Vendor[] = [
  { name: "Bravo Pipes", bills: 3 },
  { name: "Alpha Pumps", bills: 12 },
  { name: "Charlie Valves", bills: 1 },
];

function firstColumn() {
  return screen
    .getAllByRole("row")
    .slice(1)
    .map((row) => row.querySelector("td")?.textContent);
}

describe("DataTable", () => {
  it("renders rows in data order until a header is clicked", () => {
    render(<DataTable columns={columns} data={data} empty={{ title: "No vendors" }} />);
    expect(firstColumn()).toEqual(["Bravo Pipes", "Alpha Pumps", "Charlie Valves"]);
  });

  it("sorts text and numbers both ways from the header button", async () => {
    const user = userEvent.setup();
    render(<DataTable columns={columns} data={data} empty={{ title: "No vendors" }} />);

    await user.click(screen.getByRole("button", { name: "Vendor" }));
    expect(firstColumn()).toEqual(["Alpha Pumps", "Bravo Pipes", "Charlie Valves"]);
    await user.click(screen.getByRole("button", { name: "Vendor" }));
    expect(firstColumn()).toEqual(["Charlie Valves", "Bravo Pipes", "Alpha Pumps"]);

    await user.click(screen.getByRole("button", { name: "Bills" }));
    const bills = screen
      .getAllByRole("row")
      .slice(1)
      .map((row) => row.querySelectorAll("td")[1]?.textContent);
    // Numbers sort descending first, matching TanStack's default.
    expect(bills).toEqual(["12", "3", "1"]);
  });

  it("leaves unsortable columns as plain headers", () => {
    render(<DataTable columns={columns} data={data} empty={{ title: "No vendors" }} />);
    expect(screen.queryByRole("button", { name: "Note" })).toBeNull();
    expect(screen.getByRole("columnheader", { name: "Note" })).toBeTruthy();
  });

  it("shows the empty state instead of a table when there are no rows", () => {
    render(<DataTable columns={columns} data={[]} empty={{ title: "No vendors" }} />);
    expect(screen.getByText("No vendors")).toBeTruthy();
    expect(screen.queryByRole("table")).toBeNull();
  });
});
