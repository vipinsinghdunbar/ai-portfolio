import { DataTable, PageHeader, StatusBadge, type Column } from "@portfolio/ui";
import type { LabelSummary } from "../api";
import { STATUS_BADGE } from "../labels";

const SPLIT_ORDER = { dev: 0, test: 1, heldout: 2 } as const;

export interface LabelListProps {
  rows: LabelSummary[];
}

/** Review queue: one row per layout template's draft gold mapping. */
export function LabelList({ rows }: LabelListProps) {
  const approved = rows.filter((r) => r.status === "approved").length;
  const columns: Column<LabelSummary>[] = [
    {
      key: "template_id",
      header: "Layout",
      render: (r) => (
        <a className="text-primary underline" href={`#/labels/${encodeURIComponent(r.template_id)}`}>
          {r.template_id}
        </a>
      ),
      sortValue: (r) => r.template_id,
    },
    { key: "split", header: "Split", sortValue: (r) => SPLIT_ORDER[r.split] },
    { key: "format", header: "Format", sortValue: (r) => r.format },
    { key: "columns", header: "Mapped columns", align: "right", sortValue: (r) => r.columns },
    {
      key: "status",
      header: "Status",
      render: (r) => <StatusBadge {...STATUS_BADGE[r.status]} />,
      sortValue: (r) => r.status,
    },
    {
      key: "decided_by",
      header: "Decided by",
      render: (r) => r.decision?.decided_by ?? "—",
      sortValue: (r) => r.decision?.decided_by ?? "",
    },
  ];
  return (
    <>
      <PageHeader
        title="Gold label review"
        description={`${approved} of ${rows.length} layouts approved. Only approved labels count in headline metrics. All files are SYNTHETIC sample data.`}
      />
      <DataTable caption="Draft gold mappings by layout" columns={columns} rows={rows} rowKey={(r) => r.template_id} />
    </>
  );
}
