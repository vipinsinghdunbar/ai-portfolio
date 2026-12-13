import { Button, ConfirmDialog, DataTable, EmptyState, ErrorState, PageHeader, StatusBadge, type Column, type Status } from "@portfolio/ui";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { onboardingApi, type ApiError, type Me, type Onboarding, type OnboardingStatus } from "../api";
import { canWrite } from "../roles";
import { asApiError, relativeTime, type Load } from "../shell";
import { NewOnboardingDialog } from "./NewOnboardingDialog";

export const ONBOARDING_BADGE: Record<OnboardingStatus, { status: Status; label: string }> = {
  draft: { status: "pending", label: "Draft" },
  in_review: { status: "info", label: "In review" },
  approved: { status: "pass", label: "Approved" },
  archived: { status: "warning", label: "Archived" },
};

const DOC_LABEL = { invoice: "Invoice", credit_note: "Credit note" } as const;

export interface OnboardingListProps {
  me: Me | null;
  onAuthError: (e: ApiError) => void;
}

type Filter = "" | OnboardingStatus;

/** S1: every onboarding, newest first; archived ones only when that filter is chosen. */
export function OnboardingList({ me, onAuthError }: OnboardingListProps) {
  const [filter, setFilter] = useState<Filter>("");
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState("");
  const [epoch, setEpoch] = useState(0);
  const key = `${filter}|${search}|${epoch}`;
  const [result, setResult] = useState<{ key: string; load: Load<Onboarding[]> } | null>(null);
  const load: Load<Onboarding[]> = result && result.key === key ? result.load : { state: "loading" };
  const [creating, setCreating] = useState(false);
  const [archiving, setArchiving] = useState<Onboarding | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const writable = canWrite(me);
  const reload = useCallback(() => setEpoch((n) => n + 1), []);

  useEffect(() => {
    let live = true;
    onboardingApi.list({ status: filter || undefined, q: search }).then(
      (page) => live && setResult({ key, load: { state: "ok", data: page.items } }),
      (e: unknown) => {
        if (!live) return;
        const err = asApiError(e);
        if (err.status === 401 || err.status === 403) onAuthError(err);
        else setResult({ key, load: { state: "error", error: err } });
      },
    );
    return () => {
      live = false;
    };
  }, [filter, search, key, onAuthError]);

  const archive = async (item: Onboarding) => {
    try {
      await onboardingApi.archive(item.id);
      setNotice(`${item.partner_name} archived.`);
    } catch (e) {
      setNotice(`Not archived: ${asApiError(e).message}`);
    }
    reload();
  };

  const columns: Column<Onboarding>[] = [
    {
      key: "partner_name",
      header: "Partner",
      render: (r) => (
        <a className="text-primary underline" href={`#/onboardings/${encodeURIComponent(r.id)}`}>
          {r.partner_name}
        </a>
      ),
      sortValue: (r) => r.partner_name.toLowerCase(),
    },
    { key: "country", header: "Country", sortValue: (r) => r.country },
    {
      key: "status",
      header: "Status",
      render: (r) => <StatusBadge {...ONBOARDING_BADGE[r.status]} />,
      sortValue: (r) => r.status,
    },
    { key: "doc_types", header: "Documents", render: (r) => r.doc_types.map((d) => DOC_LABEL[d]).join(", ") },
    { key: "owner_id", header: "Owner", sortValue: (r) => r.owner_id },
    {
      key: "updated_at",
      header: "Last activity",
      render: (r) => <time dateTime={r.updated_at}>{relativeTime(r.updated_at)}</time>,
      sortValue: (r) => r.updated_at,
    },
    {
      key: "actions",
      header: "Actions",
      render: (r) => (
        <span className="flex gap-2">
          <a className="text-primary underline" href={`#/onboardings/${encodeURIComponent(r.id)}`} aria-label={`Open ${r.partner_name}`}>
            Open
          </a>
          {writable && r.status !== "archived" && (
            <Button variant="ghost" className="px-1 py-0" onClick={() => setArchiving(r)} aria-label={`Archive ${r.partner_name}`}>
              Archive
            </Button>
          )}
        </span>
      ),
    },
  ];

  const submitSearch = (event: FormEvent) => {
    event.preventDefault();
    setSearch(query);
  };

  const newButton = writable ? (
    <Button variant="primary" onClick={() => setCreating(true)}>
      New onboarding
    </Button>
  ) : undefined;

  let body;
  if (load.state === "loading") {
    body = (
      <div role="status" aria-label="Loading onboardings" className="flex flex-col gap-2">
        {Array.from({ length: 8 }, (_, i) => (
          <div key={i} className="h-8 w-full animate-pulse rounded-control bg-surface-alt" />
        ))}
      </div>
    );
  } else if (load.state === "error") {
    body = <ErrorState message={load.error.message} requestId={load.error.requestId} onRetry={reload} />;
  } else if (load.data.length === 0 && !filter && !search) {
    body = (
      <EmptyState
        title="No onboardings yet"
        description="No onboardings yet. Create one to upload a partner's sample export."
        action={newButton}
      />
    );
  } else {
    body = (
      <DataTable
        caption={`Onboardings (${load.data.length})`}
        columns={columns}
        rows={load.data}
        rowKey={(r) => r.id}
        empty={<p className="p-4 text-ink-muted">No onboardings match these filters.</p>}
      />
    );
  }

  return (
    <>
      <PageHeader
        title="Onboardings"
        description="Each onboarding turns one partner's invoice export into Peppol BIS Billing 3.0. Sample files here are SYNTHETIC unless a pilot says otherwise."
        action={newButton}
      />
      <div className="mb-3 flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1 text-sm">
          <span className="font-medium">Status</span>
          <select
            value={filter}
            onChange={(e) => setFilter(e.target.value as Filter)}
            className="rounded-control border border-border bg-surface px-2 py-1"
          >
            <option value="">All active</option>
            <option value="draft">Draft</option>
            <option value="in_review">In review</option>
            <option value="approved">Approved</option>
            <option value="archived">Archived</option>
          </select>
        </label>
        <form role="search" onSubmit={submitSearch} className="flex items-end gap-2">
          <label className="flex flex-col gap-1 text-sm">
            <span className="font-medium">Search partner</span>
            <input
              type="search"
              value={query}
              maxLength={200}
              onChange={(e) => setQuery(e.target.value)}
              className="rounded-control border border-border bg-surface px-2 py-1"
            />
          </label>
          <Button type="submit">Search</Button>
        </form>
      </div>
      <div role="status" aria-live="polite" className="mb-2 min-h-5">
        {notice}
      </div>
      {body}
      <NewOnboardingDialog
        open={creating}
        onOpenChange={setCreating}
        onCreated={(item) => {
          window.location.hash = `#/onboardings/${encodeURIComponent(item.id)}`;
        }}
      />
      {archiving && (
        <ConfirmDialog
          open
          onOpenChange={(open) => !open && setArchiving(null)}
          title={`Archive ${archiving.partner_name}?`}
          consequence="The onboarding disappears from the active list and can no longer be edited. An admin can restore it."
          confirmLabel="Archive"
          destructive
          onConfirm={() => void archive(archiving)}
        />
      )}
    </>
  );
}
