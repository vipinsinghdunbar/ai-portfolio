import { ExternalLink } from "lucide-react";
import { ConfidenceMeter } from "./ConfidenceMeter";
import { StatusBadge, type Status } from "./StatusBadge";

export interface EvidenceSource {
  label: string;
  version?: string;
  href?: string;
}

export interface EvidenceCheck {
  rule: string;
  status: Status;
  detail?: string;
}

export interface EvidencePanelProps {
  title?: string;
  sources: EvidenceSource[];
  checks: EvidenceCheck[];
  confidence?: number;
  /** "replay" marks recorded LLM output in the public demo. */
  mode?: "live" | "replay";
}

/** Sources, confidence and the rules that checked an AI output (principle 1). */
export function EvidencePanel({ title = "Evidence", sources, checks, confidence, mode }: EvidencePanelProps) {
  return (
    <aside aria-label={title} className="flex flex-col gap-3 rounded-panel border border-border bg-surface-alt p-3">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold text-ink">{title}</h2>
        {mode === "replay" && <StatusBadge status="info" label="Recorded (replay)" />}
      </div>
      {confidence !== undefined && <ConfidenceMeter value={confidence} />}
      <div>
        <h3 className="text-xs font-medium text-ink-muted">Sources</h3>
        {sources.length === 0 ? (
          <p className="text-xs text-ink-muted">No sources recorded.</p>
        ) : (
          <ul className="mt-1 flex flex-col gap-1">
            {sources.map((s) => (
              <li key={`${s.label}@${s.version ?? ""}`} className="text-xs text-ink">
                {s.href ? (
                  <a href={s.href} className="inline-flex items-center gap-1 text-primary underline">
                    {s.label}
                    <ExternalLink className="size-3" aria-hidden />
                  </a>
                ) : (
                  s.label
                )}
                {s.version && <span className="text-ink-muted"> · {s.version}</span>}
              </li>
            ))}
          </ul>
        )}
      </div>
      <div>
        <h3 className="text-xs font-medium text-ink-muted">Checks</h3>
        <ul className="mt-1 flex flex-col gap-1">
          {checks.map((c) => (
            <li key={c.rule} className="flex items-start gap-2 text-xs text-ink">
              <StatusBadge status={c.status} />
              <span>
                <code>{c.rule}</code>
                {c.detail && <span className="text-ink-muted"> {c.detail}</span>}
              </span>
            </li>
          ))}
        </ul>
      </div>
    </aside>
  );
}
