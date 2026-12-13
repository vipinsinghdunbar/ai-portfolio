import { Button, DataTable, ErrorState, Skeleton, StatusBadge, type Column } from "@portfolio/ui";
import { useCallback, useEffect, useRef, useState, type ChangeEvent, type DragEvent } from "react";
import {
  ACCEPTED_EXTENSIONS,
  MAX_UPLOAD_BYTES,
  onboardingApi,
  uploadSample,
  type ApiError,
  type ColumnProfile,
  type FileProfile,
  type Job,
  type Me,
  type Onboarding,
  type ProfileOut,
  type SampleFile,
  type Structure,
  type StructureCorrection,
} from "../api";
import { canWrite } from "../roles";
import { asApiError, formatBytes, type Load } from "../shell";

export interface SamplesStepProps {
  onboarding: Onboarding;
  me: Me | null;
  onAuthError: (e: ApiError) => void;
}

type ProfileState = { state: "loading" } | { state: "ok"; data: ProfileOut } | { state: "error"; message: string };
type UploadState = { key: string; name: string; progress: number; error: string | null };
type DraftState =
  | { state: "idle" }
  | { state: "running"; job: Job | null }
  | { state: "done"; job: Job }
  | { state: "error"; message: string };

const STRUCTURE_LABEL: Record<Structure, string> = {
  flat: "one row per invoice line",
  records: "header and line records",
  wide: "one row per invoice with repeated line columns",
  nested: "nested documents",
};

/** Client-side check before upload; the API enforces the same limits. */
export function rejectReason(file: File): string | null {
  const dot = file.name.lastIndexOf(".");
  const ext = dot >= 0 ? file.name.slice(dot).toLowerCase() : "";
  if (!ACCEPTED_EXTENSIONS.includes(ext)) return `${file.name}: only CSV, XLSX, XML and JSON files are accepted.`;
  if (file.size > MAX_UPLOAD_BYTES)
    return `${file.name}: file is ${formatBytes(file.size)}; the limit is ${formatBytes(MAX_UPLOAD_BYTES)}.`;
  return null;
}

/** The structure banner sentence (S3): what we think identifies an invoice. */
export function structureSummary(p: FileProfile): string {
  const counts =
    p.invoices != null ? ` ${p.invoices} ${p.invoices === 1 ? "invoice" : "invoices"} in ${p.rows} rows.` : ` ${p.rows} rows.`;
  if (p.structure === "flat" && p.invoice_key) {
    const lines = p.invoices ? Math.round((p.rows / p.invoices) * 10) / 10 : null;
    return `We think each invoice is identified by ${p.invoice_key}${lines ? ` and has about ${lines} lines on average` : ""}.${counts}`;
  }
  if (p.structure === "records" && p.record_type_column)
    return `We think the column ${p.record_type_column} marks header records (${p.header_record_value ?? "?"}) and line records.${counts}`;
  return `We think the file has ${STRUCTURE_LABEL[p.structure]}.${counts}`;
}

function confirmed(p: ProfileState | undefined): boolean {
  return p?.state === "ok" && p.data.corrected_by !== null;
}

/** S3: upload samples, check their profiles, confirm the structure, then request a draft. */
export function SamplesStep({ onboarding, me, onAuthError }: SamplesStepProps) {
  const writable = canWrite(me) && onboarding.status !== "archived";
  const [files, setFiles] = useState<Load<SampleFile[]>>({ state: "loading" });
  const [profiles, setProfiles] = useState<Record<string, ProfileState>>({});
  const [uploads, setUploads] = useState<UploadState[]>([]);
  const [rejections, setRejections] = useState<string[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [draft, setDraft] = useState<DraftState>({ state: "idle" });
  const [epoch, setEpoch] = useState(0);
  const [dragging, setDragging] = useState(false);
  const live = useRef(true);
  useEffect(() => {
    live.current = true;
    return () => {
      live.current = false;
    };
  }, []);

  const fail = useCallback(
    (e: unknown): string => {
      const err = asApiError(e);
      if (err.status === 401 || err.status === 403) onAuthError(err);
      return err.message;
    },
    [onAuthError],
  );

  const loadProfile = useCallback(
    (fileId: string) => {
      setProfiles((p) => ({ ...p, [fileId]: { state: "loading" } }));
      onboardingApi.profile(fileId).then(
        (data) => live.current && setProfiles((p) => ({ ...p, [fileId]: { state: "ok", data } })),
        (e: unknown) => live.current && setProfiles((p) => ({ ...p, [fileId]: { state: "error", message: fail(e) } })),
      );
    },
    [fail],
  );

  useEffect(() => {
    onboardingApi.files(onboarding.id).then(
      (data) => {
        if (!live.current) return;
        setFiles({ state: "ok", data });
        data.forEach((f) => loadProfile(f.id));
        setSelected((cur) => cur ?? data[0]?.id ?? null);
      },
      (e: unknown) => {
        if (!live.current) return;
        const err = asApiError(e);
        if (err.status === 401 || err.status === 403) onAuthError(err);
        else setFiles({ state: "error", error: err });
      },
    );
  }, [onboarding.id, epoch, loadProfile, onAuthError]);

  const addFiles = async (list: File[]) => {
    const reasons: string[] = [];
    const accepted: File[] = [];
    for (const f of list) {
      const reason = rejectReason(f);
      if (reason) reasons.push(reason);
      else accepted.push(f);
    }
    setRejections(reasons);
    for (const file of accepted) {
      const key = `${file.name}-${file.size}-${Date.now()}`;
      setUploads((u) => [...u, { key, name: file.name, progress: 0, error: null }]);
      try {
        const item = await uploadSample(onboarding.id, file, (progress) =>
          setUploads((u) => u.map((x) => (x.key === key ? { ...x, progress } : x))),
        );
        setUploads((u) => u.filter((x) => x.key !== key));
        setFiles((cur) => (cur.state === "ok" ? { state: "ok", data: [...cur.data, item] } : cur));
        setSelected(item.id);
        loadProfile(item.id);
      } catch (e) {
        const message = fail(e);
        setUploads((u) => u.map((x) => (x.key === key ? { ...x, error: message } : x)));
      }
    }
  };

  const onPick = (e: ChangeEvent<HTMLInputElement>) => {
    void addFiles(Array.from(e.target.files ?? []));
    e.target.value = "";
  };
  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setDragging(false);
    if (writable) void addFiles(Array.from(e.dataTransfer.files));
  };

  const correct = async (fileId: string, body: StructureCorrection) => {
    const current = profiles[fileId];
    if (current?.state !== "ok") return;
    try {
      const data = await onboardingApi.correct(fileId, body, current.data.row_version);
      setProfiles((p) => ({ ...p, [fileId]: { state: "ok", data } }));
    } catch (e) {
      const message = fail(e);
      setProfiles((p) => ({ ...p, [fileId]: { state: "error", message: `Not saved: ${message}` } }));
    }
  };

  const requestDraft = async () => {
    setDraft({ state: "running", job: null });
    try {
      const accepted = await onboardingApi.draft(onboarding.id);
      for (;;) {
        const job = await onboardingApi.job(accepted.status_url);
        if (!live.current) return;
        if (job.done) {
          setDraft(job.status === "succeeded" ? { state: "done", job } : { state: "error", message: job.error ?? "The draft failed." });
          return;
        }
        setDraft({ state: "running", job });
        await new Promise((r) => setTimeout(r, 1000));
      }
    } catch (e) {
      setDraft({ state: "error", message: fail(e) });
    }
  };

  if (files.state === "loading") return <Skeleton className="h-32 w-full" label="Loading sample files" />;
  if (files.state === "error")
    return <ErrorState message={files.error.message} requestId={files.error.requestId} onRetry={() => setEpoch((n) => n + 1)} />;

  const rows = files.data;
  const allConfirmed = rows.length > 0 && rows.every((f) => confirmed(profiles[f.id]));
  const selectedFile = rows.find((f) => f.id === selected) ?? null;
  const selectedProfile = selectedFile ? profiles[selectedFile.id] : undefined;

  const columns: Column<SampleFile>[] = [
    {
      key: "filename",
      header: "Name",
      render: (f) => (
        <Button
          variant="ghost"
          className="px-1 py-0 underline"
          aria-pressed={f.id === selected}
          aria-label={`Show profile of ${f.filename}`}
          onClick={() => setSelected(f.id)}
        >
          {f.filename}
        </Button>
      ),
      sortValue: (f) => f.filename,
    },
    { key: "kind", header: "Type", render: (f) => f.kind.toUpperCase(), sortValue: (f) => f.kind },
    { key: "size_bytes", header: "Size", align: "right", render: (f) => formatBytes(f.size_bytes), sortValue: (f) => f.size_bytes },
    { key: "encoding", header: "Encoding", render: (f) => f.encoding ?? "—" },
    {
      key: "rows",
      header: "Rows",
      align: "right",
      render: (f) => {
        const p = profiles[f.id];
        return p?.state === "ok" ? p.data.profile.rows : "—";
      },
    },
    {
      key: "status",
      header: "Status",
      render: (f) => {
        const p = profiles[f.id];
        if (!p || p.state === "loading") return <StatusBadge status="pending" label="Profiling" />;
        if (p.state === "error") return <StatusBadge status="fail" label="Failed" />;
        return p.data.corrected_by ? (
          <StatusBadge status="pass" label="Ready, structure confirmed" />
        ) : (
          <StatusBadge status="warning" label="Ready, check structure" />
        );
      },
    },
    { key: "is_reference", header: "Reference", render: (f) => (f.is_reference ? "Yes" : "No") },
  ];

  return (
    <section aria-labelledby="samples-title" className="flex flex-col gap-4">
      <h2 id="samples-title" className="text-lg font-semibold">
        1 Samples
      </h2>
      {writable && (
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          className={`rounded-panel border-2 border-dashed p-4 ${dragging ? "border-primary bg-surface-alt" : "border-border"}`}
        >
          <label className="flex flex-col gap-2">
            <span className="font-medium">Add sample exports</span>
            <span className="text-ink-muted">
              Drop files here or choose them. CSV, XLSX, XML or JSON, up to 10 MB each. Use synthetic or anonymised data only.
            </span>
            <input type="file" multiple accept={ACCEPTED_EXTENSIONS.join(",")} onChange={onPick} />
          </label>
        </div>
      )}
      {rejections.length > 0 && (
        <ul role="alert" className="text-danger">
          {rejections.map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
      )}
      {uploads.length > 0 && (
        <ul aria-label="Uploads" className="flex flex-col gap-1">
          {uploads.map((u) => (
            <li key={u.key} className="flex items-center gap-2">
              <span>{u.name}</span>
              {u.error ? (
                <span role="alert" className="text-danger">
                  Not uploaded: {u.error}
                </span>
              ) : (
                <progress max={1} value={u.progress} aria-label={`Uploading ${u.name}`} />
              )}
            </li>
          ))}
        </ul>
      )}
      {rows.length === 0 ? (
        <p className="text-ink-muted">No sample files yet. Upload at least one export from this partner to see its profile.</p>
      ) : (
        <DataTable caption={`Sample files (${rows.length})`} columns={columns} rows={rows} rowKey={(f) => f.id} />
      )}
      {selectedFile && (
        <ProfilePanel
          file={selectedFile}
          profile={selectedProfile}
          writable={writable}
          onRetry={() => loadProfile(selectedFile.id)}
          onCorrect={(body) => correct(selectedFile.id, body)}
        />
      )}
      <div className="flex flex-col gap-2 border-t border-border pt-3">
        <div>
          <Button variant="primary" disabled={!writable || !allConfirmed || draft.state === "running"} onClick={() => void requestDraft()}>
            Draft mapping
          </Button>
        </div>
        {!allConfirmed && rows.length > 0 && (
          <p className="text-ink-muted">Confirm the structure of every file to draft a mapping.</p>
        )}
        <DraftStatus draft={draft} />
      </div>
    </section>
  );
}

function DraftStatus({ draft }: { draft: DraftState }) {
  let text = "";
  if (draft.state === "running") text = `Drafting… ${draft.job?.stage ? `(${draft.job.stage})` : ""}`;
  if (draft.state === "error") text = `Draft failed: ${draft.message}`;
  if (draft.state === "done") {
    const s = draft.job.summary ?? {};
    const mapping = typeof s.mapping_id === "string" ? s.mapping_id : "";
    text =
      s.origin === "ai"
        ? `Draft ready, suggested by AI (mapping ${mapping}). Review it in the Mapping step.`
        : `Draft ready from the non-AI matcher (mapping ${mapping}) because ${String(s.fallback_reason ?? "the AI draft was unavailable")}.`;
  }
  return (
    <p role="status" aria-live="polite" className={draft.state === "error" ? "min-h-5 text-danger" : "min-h-5"}>
      {text}
    </p>
  );
}

interface ProfilePanelProps {
  file: SampleFile;
  profile: ProfileState | undefined;
  writable: boolean;
  onRetry: () => void;
  onCorrect: (body: StructureCorrection) => Promise<void>;
}

function baseCorrection(p: FileProfile): StructureCorrection {
  return {
    structure: p.structure,
    invoice_key: p.invoice_key,
    record_type_column: p.record_type_column,
    header_record_value: p.header_record_value,
  };
}

function ProfilePanel({ file, profile, writable, onRetry, onCorrect }: ProfilePanelProps) {
  const [editing, setEditing] = useState(false);
  if (!profile || profile.state === "loading") return <Skeleton className="h-24 w-full" label={`Profiling ${file.filename}`} />;
  if (profile.state === "error") return <ErrorState message={profile.message} onRetry={onRetry} />;
  const out = profile.data;
  const p = out.profile;
  const columns: Column<ColumnProfile>[] = [
    { key: "name", header: "Column", sortValue: (c) => c.name },
    { key: "kind", header: "Inferred type", sortValue: (c) => c.kind },
    {
      key: "format",
      header: "Format",
      render: (c) =>
        Object.entries(c.format)
          .map(([k, v]) => `${k} ${v === "" ? "none" : v}`)
          .join(", ") || "—",
    },
    { key: "null_rate", header: "Empty %", align: "right", render: (c) => `${Math.round(c.null_rate * 100)}%`, sortValue: (c) => c.null_rate },
    { key: "distinct_count", header: "Distinct", align: "right", sortValue: (c) => c.distinct_count },
    {
      key: "examples",
      header: "Examples",
      render: (c) => (
        <span className="flex flex-wrap gap-1">
          {c.examples.slice(0, 3).map((v, i) => (
            <code key={i} className="rounded-control bg-surface-alt px-1">
              {v}
            </code>
          ))}
        </span>
      ),
    },
    {
      key: "level",
      header: "Level",
      render: (c) =>
        writable ? (
          <select
            aria-label={`Level of ${c.name}`}
            value={c.level}
            onChange={(e) => void onCorrect({ ...baseCorrection(p), levels: { [c.name]: e.target.value as "header" | "line" } })}
            className="rounded-control border border-border bg-surface px-1"
          >
            {c.level === "unknown" && <option value="unknown">Unknown</option>}
            <option value="header">Header</option>
            <option value="line">Line</option>
          </select>
        ) : (
          c.level
        ),
    },
  ];
  return (
    <section aria-labelledby="profile-title" className="flex flex-col gap-3 rounded-panel border border-border p-3">
      <h3 id="profile-title" className="font-semibold">
        Profile of {file.filename}
      </h3>
      <p className="text-sm text-ink-muted">
        Encoding {file.encoding ?? "not applicable"} · delimiter {file.delimiter ?? "not applicable"}
        {file.sheet ? ` · sheet ${file.sheet}` : ""}
      </p>
      <div className={`rounded-panel border p-3 ${out.corrected_by ? "border-success" : "border-warning"}`}>
        <p>{structureSummary(p)}</p>
        {out.corrected_by ? (
          <p className="text-sm text-ink-muted">Structure confirmed by {out.corrected_by}.</p>
        ) : (
          writable &&
          !editing && (
            <div className="mt-2 flex gap-2">
              <Button onClick={() => setEditing(true)}>Correct</Button>
              <Button variant="primary" onClick={() => void onCorrect(baseCorrection(p))}>
                Looks right
              </Button>
            </div>
          )
        )}
        {writable && out.corrected_by && !editing && (
          <Button variant="ghost" className="mt-1 px-1" onClick={() => setEditing(true)}>
            Change structure
          </Button>
        )}
        {editing && (
          <StructureForm
            profile={p}
            onCancel={() => setEditing(false)}
            onSave={async (body) => {
              await onCorrect(body);
              setEditing(false);
            }}
          />
        )}
      </div>
      <DataTable caption={`Columns of ${file.filename} (${p.columns.length})`} columns={columns} rows={p.columns} rowKey={(c) => c.name} />
    </section>
  );
}

function StructureForm({
  profile,
  onCancel,
  onSave,
}: {
  profile: FileProfile;
  onCancel: () => void;
  onSave: (body: StructureCorrection) => Promise<void>;
}) {
  const names = profile.columns.map((c) => c.name);
  const [structure, setStructure] = useState<Structure>(profile.structure);
  const [key, setKey] = useState(profile.invoice_key ?? names[0] ?? "");
  const [recordCol, setRecordCol] = useState(profile.record_type_column ?? names[0] ?? "");
  const [headerValue, setHeaderValue] = useState(profile.header_record_value ?? "");
  const valid = structure === "flat" ? names.includes(key) : structure === "records" ? names.includes(recordCol) && headerValue.trim() !== "" : true;
  const field = "rounded-control border border-border bg-surface px-2 py-1";
  return (
    <form
      className="mt-3 flex flex-col gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        if (!valid) return;
        void onSave({
          structure,
          invoice_key: structure === "flat" ? key : null,
          record_type_column: structure === "records" ? recordCol : null,
          header_record_value: structure === "records" ? headerValue.trim() : null,
        });
      }}
    >
      <label className="flex flex-col gap-1">
        <span className="font-medium">File structure</span>
        <select className={field} value={structure} onChange={(e) => setStructure(e.target.value as Structure)}>
          {(Object.keys(STRUCTURE_LABEL) as Structure[]).map((s) => (
            <option key={s} value={s}>
              {STRUCTURE_LABEL[s]}
            </option>
          ))}
        </select>
      </label>
      {structure === "flat" && (
        <label className="flex flex-col gap-1">
          <span className="font-medium">Column that identifies an invoice</span>
          <select className={field} value={key} onChange={(e) => setKey(e.target.value)}>
            {names.map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
        </label>
      )}
      {structure === "records" && (
        <>
          <label className="flex flex-col gap-1">
            <span className="font-medium">Record type column</span>
            <select className={field} value={recordCol} onChange={(e) => setRecordCol(e.target.value)}>
              {names.map((n) => (
                <option key={n}>{n}</option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1">
            <span className="font-medium">Value that marks a header record</span>
            <input className={field} value={headerValue} maxLength={10} onChange={(e) => setHeaderValue(e.target.value)} />
          </label>
        </>
      )}
      <div className="flex gap-2">
        <Button onClick={onCancel}>Cancel</Button>
        <Button type="submit" variant="primary" disabled={!valid}>
          Save structure
        </Button>
      </div>
    </form>
  );
}
