/**
 * Component stories: one render per state. Used by the jsdom axe test and by the gallery
 * page (gallery/), which a real browser checks with axe including colour contrast.
 * Sample values only, labelled as such.
 */
import { useState, type ReactNode } from "react";
import { AppShell, PageHeader } from "./components/AppShell";
import { Button } from "./components/Button";
import { ConfidenceMeter } from "./components/ConfidenceMeter";
import { ConfirmDialog } from "./components/ConfirmDialog";
import { DataTable, type Column } from "./components/DataTable";
import { EvidencePanel } from "./components/EvidencePanel";
import { MetricCard } from "./components/MetricCard";
import { EmptyState, ErrorState, Skeleton } from "./components/States";
import { StatusBadge } from "./components/StatusBadge";

export interface Story {
  name: string;
  render: () => ReactNode;
}

interface SampleRow {
  id: string;
  field: string;
  confidence: number;
  status: "pass" | "warning" | "fail";
}

const SAMPLE_ROWS: SampleRow[] = [
  { id: "1", field: "Invoice number", confidence: 0.97, status: "pass" },
  { id: "2", field: "Buyer VAT ID", confidence: 0.71, status: "warning" },
  { id: "3", field: "Due date", confidence: 0.42, status: "fail" },
];

const COLUMNS: Column<SampleRow>[] = [
  { key: "field", header: "Field", sortValue: (r) => r.field },
  { key: "confidence", header: "Confidence", sortValue: (r) => r.confidence, render: (r) => <ConfidenceMeter value={r.confidence} /> },
  { key: "status", header: "Status", render: (r) => <StatusBadge status={r.status} /> },
];

function DialogStory() {
  const [open, setOpen] = useState(true);
  return (
    <div>
      <Button variant="danger" onClick={() => setOpen(true)}>
        Reject mapping
      </Button>
      <ConfirmDialog
        open={open}
        onOpenChange={setOpen}
        title="Reject this mapping?"
        consequence="The mapping goes back to draft and its reviewer is notified."
        confirmLabel="Reject"
        destructive
        onConfirm={() => undefined}
      />
    </div>
  );
}

export const stories: Story[] = [
  {
    name: "Buttons",
    render: () => (
      <div className="flex gap-2">
        <Button variant="primary">Approve</Button>
        <Button>Edit</Button>
        <Button variant="danger">Reject</Button>
        <Button variant="ghost">Details</Button>
        <Button disabled>Disabled</Button>
      </div>
    ),
  },
  {
    name: "StatusBadge",
    render: () => (
      <div className="flex gap-2">
        {(["pass", "fail", "warning", "pending", "info"] as const).map((s) => (
          <StatusBadge key={s} status={s} />
        ))}
      </div>
    ),
  },
  {
    name: "ConfidenceMeter",
    render: () => (
      <div className="flex flex-col gap-2">
        <ConfidenceMeter value={0.93} />
        <ConfidenceMeter value={0.66} />
        <ConfidenceMeter value={0.31} />
      </div>
    ),
  },
  {
    name: "MetricCard",
    render: () => (
      <div className="grid grid-cols-2 gap-2">
        <MetricCard label="Mapping accuracy" value={0.912} baseline={0.85} provenance="sample" format={(n) => n.toFixed(3)} />
        <MetricCard label="Time to first valid invoice" value={null} provenance="measured" />
      </div>
    ),
  },
  {
    name: "DataTable",
    render: () => <DataTable caption="Field mappings (sample data)" columns={COLUMNS} rows={SAMPLE_ROWS} rowKey={(r) => r.id} pageSize={2} />,
  },
  {
    name: "DataTable empty",
    render: () => <DataTable caption="Field mappings" columns={COLUMNS} rows={[]} rowKey={(r) => r.id} empty="No mappings yet." />,
  },
  {
    name: "EvidencePanel",
    render: () => (
      <EvidencePanel
        confidence={0.88}
        mode="replay"
        sources={[{ label: "Peppol BIS 3.0", version: "3.0.18", href: "https://example.invalid/bis" }, { label: "Sample invoice 07" }]}
        checks={[
          { rule: "BR-CO-15", status: "pass" },
          { rule: "PEPPOL-EN16931-R008", status: "fail", detail: "empty element" },
        ]}
      />
    ),
  },
  {
    name: "EmptyState",
    render: () => <EmptyState title="No projects yet" description="Projects you create appear here." action={<Button variant="primary">New project</Button>} />,
  },
  {
    name: "ErrorState",
    render: () => <ErrorState message="We could not load the mappings." hint="Check your connection and try again." requestId="01JF000000000000000000000" onRetry={() => undefined} />,
  },
  { name: "Skeleton", render: () => <Skeleton label="Loading mappings" /> },
  { name: "ConfirmDialog", render: () => <DialogStory /> },
  {
    name: "AppShell",
    render: () => (
      <AppShell
        product="Onboarding Copilot"
        environment="demo"
        nav={[
          { label: "Projects", href: "#projects", current: true },
          { label: "Evaluations", href: "#evals" },
        ]}
        user={<span className="text-sm">vipin</span>}
      >
        <PageHeader title="Projects" description="Supplier onboarding projects." action={<Button variant="primary">New project</Button>} />
      </AppShell>
    ),
  },
];
