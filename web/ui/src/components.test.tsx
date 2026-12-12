import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import {
  ConfidenceMeter,
  ConfirmDialog,
  DataTable,
  ErrorState,
  MetricCard,
  StatusBadge,
  UI_VERSION,
  bandFor,
  type Column,
} from "./index";

describe("StatusBadge", () => {
  it("always shows a text label next to the icon", () => {
    render(<StatusBadge status="fail" />);
    expect(screen.getByText("Fail")).toBeInTheDocument();
  });
  it("accepts a custom label", () => {
    render(<StatusBadge status="warning" label="Low confidence" />);
    expect(screen.getByText("Low confidence")).toBeInTheDocument();
  });
});

describe("ConfidenceMeter", () => {
  it.each([
    [0.85, "high"],
    [0.849, "medium"],
    [0.6, "medium"],
    [0.599, "low"],
  ] as const)("bands %s as %s", (v, band) => {
    expect(bandFor(v)).toBe(band);
  });
  it("exposes value and band to assistive tech", () => {
    render(<ConfidenceMeter value={0.66} />);
    const m = screen.getByRole("meter", { name: "Confidence" });
    expect(m).toHaveAttribute("aria-valuenow", "66");
    expect(m).toHaveAttribute("aria-valuetext", "66% (Medium)");
  });
  it.each([-0.1, 1.1, Number.NaN])("rejects %s", (v) => {
    expect(() => render(<ConfidenceMeter value={v} />)).toThrow(RangeError);
  });
});

describe("MetricCard", () => {
  it("shows the honest placeholder when unmeasured", () => {
    render(<MetricCard label="Accuracy" value={null} provenance="measured" />);
    expect(screen.getByText("TBD (not yet measured)")).toBeInTheDocument();
  });
  it("labels sample data and shows delta", () => {
    render(<MetricCard label="Accuracy" value={0.9} baseline={0.8} provenance="sample" format={(n) => n.toFixed(2)} />);
    expect(screen.getByText("Sample data")).toBeInTheDocument();
    expect(screen.getByText(/Δ \+0\.10/)).toBeInTheDocument();
  });
});

describe("ErrorState", () => {
  it("announces the error, shows the request ID and retries", async () => {
    const retry = vi.fn();
    render(<ErrorState message="Could not load." requestId="REQ1" onRetry={retry} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Could not load.");
    expect(screen.getByText("REQ1")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(retry).toHaveBeenCalledOnce();
  });
});

interface Row {
  id: string;
  name: string;
  n: number;
}
const cols: Column<Row>[] = [
  { key: "name", header: "Name", sortValue: (r) => r.name },
  { key: "n", header: "Count", sortValue: (r) => r.n, align: "right" },
  { key: "id", header: "ID" },
];
const rows: Row[] = [
  { id: "a", name: "Charlie", n: 2 },
  { id: "b", name: "Alpha", n: 3 },
  { id: "c", name: "Bravo", n: 1 },
];
const names = () =>
  screen
    .getAllByRole("row")
    .slice(1)
    .map((r) => within(r).getAllByRole("cell")[0]?.textContent);

describe("DataTable", () => {
  it("sorts by keyboard-operable header buttons and sets aria-sort", async () => {
    render(<DataTable caption="People" columns={cols} rows={rows} rowKey={(r) => r.id} />);
    expect(screen.getByRole("table", { name: "People" })).toBeInTheDocument();
    const header = screen.getByRole("columnheader", { name: /Name/ });
    expect(header).toHaveAttribute("aria-sort", "none");
    expect(screen.getByRole("columnheader", { name: "ID" })).not.toHaveAttribute("aria-sort");
    await userEvent.click(screen.getByRole("button", { name: /Name/ }));
    expect(names()).toEqual(["Alpha", "Bravo", "Charlie"]);
    expect(header).toHaveAttribute("aria-sort", "ascending");
    await userEvent.click(screen.getByRole("button", { name: /Name/ }));
    expect(names()).toEqual(["Charlie", "Bravo", "Alpha"]);
    expect(header).toHaveAttribute("aria-sort", "descending");
  });

  it("paginates", async () => {
    render(<DataTable caption="People" columns={cols} rows={rows} rowKey={(r) => r.id} pageSize={2} />);
    expect(names()).toHaveLength(2);
    expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByText("Page 2 of 2")).toBeInTheDocument();
    expect(names()).toEqual(["Bravo"]);
  });

  it("shows the empty message", () => {
    render(<DataTable caption="People" columns={cols} rows={[]} rowKey={(r) => r.id} empty="Nobody yet." />);
    expect(screen.getByText("Nobody yet.")).toBeInTheDocument();
  });
});

function Harness({ onConfirm }: { onConfirm: () => void }) {
  const [open, setOpen] = useState(true);
  return (
    <ConfirmDialog
      open={open}
      onOpenChange={setOpen}
      title="Reject?"
      consequence="It goes back to draft."
      confirmLabel="Reject"
      destructive
      onConfirm={onConfirm}
    />
  );
}

describe("ConfirmDialog", () => {
  it("shows the consequence and confirms", async () => {
    const confirm = vi.fn();
    render(<Harness onConfirm={confirm} />);
    const dialog = screen.getByRole("dialog", { name: "Reject?" });
    expect(dialog).toHaveAccessibleDescription("It goes back to draft.");
    await userEvent.click(within(dialog).getByRole("button", { name: "Reject" }));
    expect(confirm).toHaveBeenCalledOnce();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("Escape cancels without acting", async () => {
    const confirm = vi.fn();
    render(<Harness onConfirm={confirm} />);
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(confirm).not.toHaveBeenCalled();
  });

  it("refuses to render without consequence text", () => {
    expect(() =>
      render(<ConfirmDialog open onOpenChange={() => undefined} title="x" consequence=" " confirmLabel="OK" onConfirm={() => undefined} />),
    ).toThrow(/consequence/);
  });
});

it("exports a version", () => {
  expect(UI_VERSION).toBe("0.1.0");
});
