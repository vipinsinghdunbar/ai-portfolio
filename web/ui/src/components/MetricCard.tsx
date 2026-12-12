export interface MetricCardProps {
  label: string;
  /** `null` renders the honest placeholder "TBD (not yet measured)". */
  value: number | null;
  unit?: string;
  baseline?: number | null;
  /** Where the number comes from. Sample data is always labelled. */
  provenance: "measured" | "simulated" | "sample";
  format?: (n: number) => string;
}

const PROVENANCE_LABEL = { measured: "Measured", simulated: "Simulated", sample: "Sample data" } as const;

/** Metric with baseline, delta and a provenance label (evaluation-integrity standard). */
export function MetricCard({ label, value, unit = "", baseline = null, provenance, format = String }: MetricCardProps) {
  const delta = value !== null && baseline !== null ? value - baseline : null;
  return (
    <section aria-label={label} className="rounded-panel border border-border bg-surface p-3">
      <h3 className="text-xs font-medium text-ink-muted">{label}</h3>
      <p className="mt-1 text-xl font-semibold tabular-nums text-ink">
        {value === null ? "TBD (not yet measured)" : `${format(value)}${unit}`}
      </p>
      <p className="mt-1 flex gap-2 text-xs text-ink-muted">
        {baseline !== null && <span>Baseline {format(baseline)}{unit}</span>}
        {delta !== null && (
          <span>
            Δ {delta >= 0 ? "+" : "−"}
            {format(Math.abs(delta))}
            {unit}
          </span>
        )}
        <span className="font-medium">{PROVENANCE_LABEL[provenance]}</span>
      </p>
    </section>
  );
}
