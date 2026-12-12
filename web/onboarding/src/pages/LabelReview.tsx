import { Button, ConfirmDialog, DataTable, PageHeader, StatusBadge, type Column } from "@portfolio/ui";
import { useState, type FormEvent } from "react";
import type { GoldColumn, LabelDetail } from "../api";
import { STATUS_BADGE } from "../labels";

export interface LabelReviewProps {
  detail: LabelDetail;
  canDecide: boolean;
  busy: boolean;
  onDecide: (decision: "approved" | "rejected", note?: string) => void;
}

function transformText(t: GoldColumn["transform"]): string {
  if (!t) return "—";
  return Object.entries(t)
    .map(([k, v]) => `${k}: ${typeof v === "string" ? v : JSON.stringify(v)}`)
    .join("; ");
}

/** One gold mapping: source column → business term, with example values and derived rules. */
export function LabelReview({ detail, canDecide, busy, onDecide }: LabelReviewProps) {
  const [confirming, setConfirming] = useState(false);
  const [rejecting, setRejecting] = useState(false);
  const [note, setNote] = useState("");
  const term = (bt: string) => detail.terms[bt];

  const columns: Column<GoldColumn>[] = [
    { key: "column", header: "Source column", sortValue: (c) => c.column },
    {
      key: "bt",
      header: "Business term",
      render: (c) => (
        <span>
          <span className="font-mono">{c.bt}</span> {term(c.bt)?.name ?? ""}
          {term(c.bt)?.critical && <span className="ml-1 text-warning">(critical)</span>}
        </span>
      ),
      sortValue: (c) => c.bt,
    },
    { key: "level", header: "Level", sortValue: (c) => c.level },
    { key: "kind", header: "Kind", sortValue: (c) => c.kind },
    { key: "transform", header: "Transform", render: (c) => transformText(c.transform) },
    {
      key: "examples",
      header: "Examples (synthetic)",
      render: (c) => <span className="font-mono">{(detail.examples[c.column] ?? []).join(" · ") || "—"}</span>,
    },
  ];

  const reject = (event: FormEvent) => {
    event.preventDefault();
    if (!note.trim()) return;
    onDecide("rejected", note.trim());
  };

  return (
    <>
      <p>
        <a className="text-primary underline" href="#/labels">
          ← All layouts
        </a>
      </p>
      <PageHeader
        title={detail.template_id}
        description={`${detail.family} · ${detail.format} · ${detail.structure} · ${detail.split} split`}
        action={<StatusBadge {...STATUS_BADGE[detail.status]} />}
      />
      {detail.decision && (
        <p className="mb-3 text-ink-muted">
          Last decision: {detail.decision.decision} by {detail.decision.decided_by} on{" "}
          {new Date(detail.decision.decided_at).toLocaleString()}
          {detail.decision.note ? ` — “${detail.decision.note}”` : ""}
        </p>
      )}
      <p role="note" className="mb-3 rounded-md border border-warning p-2">
        SYNTHETIC sample data. Check that every source column maps to the right business term and
        transform. Approving makes these labels count in headline metrics.
      </p>
      <DataTable
        caption={`Column mappings (${detail.gold.columns.length})`}
        columns={columns}
        rows={detail.gold.columns}
        rowKey={(c) => `${c.column}-${c.bt}`}
        pageSize={100}
      />
      <section aria-labelledby="derived-title" className="mt-4">
        <h2 id="derived-title" className="mb-1 font-semibold">
          Terms not in the file ({detail.gold.derived.length})
        </h2>
        <ul className="list-disc pl-5">
          {detail.gold.derived.map((d) => (
            <li key={d.bt}>
              <span className="font-mono">{d.bt}</span> {term(d.bt)?.name ?? ""}: {d.rule}
            </li>
          ))}
        </ul>
      </section>
      <section aria-labelledby="parse-title" className="mt-4">
        <h2 id="parse-title" className="mb-1 font-semibold">
          Parse settings
        </h2>
        <pre className="overflow-x-auto rounded-md bg-surface-alt p-2">{JSON.stringify(detail.gold.parse, null, 2)}</pre>
      </section>
      <section aria-labelledby="decide-title" className="mt-4 border-t border-border pt-4">
        <h2 id="decide-title" className="mb-2 font-semibold">
          Decision
        </h2>
        {!canDecide ? (
          <p className="text-ink-muted">You need the approver role to approve or reject gold labels.</p>
        ) : (
          <div className="flex flex-col gap-3">
            <div className="flex gap-2">
              <Button variant="primary" disabled={busy} onClick={() => setConfirming(true)}>
                Approve gold mapping
              </Button>
              <Button variant="secondary" disabled={busy} onClick={() => setRejecting((v) => !v)} aria-expanded={rejecting}>
                Reject…
              </Button>
            </div>
            {rejecting && (
              <form onSubmit={reject} className="flex max-w-xl flex-col gap-2">
                <label htmlFor="reject-note" className="font-medium">
                  What is wrong? (required)
                </label>
                <textarea
                  id="reject-note"
                  required
                  rows={3}
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  className="rounded-md border border-border bg-surface px-2 py-1"
                />
                <div>
                  <Button type="submit" variant="danger" disabled={busy || !note.trim()}>
                    Reject gold mapping
                  </Button>
                </div>
              </form>
            )}
          </div>
        )}
      </section>
      <ConfirmDialog
        open={confirming}
        onOpenChange={setConfirming}
        title={`Approve ${detail.template_id}?`}
        consequence={`All ${detail.split} items from this layout will count as human-approved gold labels, recorded under your name. A later change to the template resets them to draft.`}
        confirmLabel="Approve"
        onConfirm={() => {
          setConfirming(false);
          onDecide("approved");
        }}
      />
    </>
  );
}
