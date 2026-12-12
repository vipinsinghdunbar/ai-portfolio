import { cn } from "../lib/cn";

export type Band = "high" | "medium" | "low";

/** Map a 0..1 score to a band. Thresholds are a product decision; these are the defaults. */
export function bandFor(value: number, thresholds = { high: 0.85, medium: 0.6 }): Band {
  if (value >= thresholds.high) return "high";
  if (value >= thresholds.medium) return "medium";
  return "low";
}

const BAND_CLS: Record<Band, string> = { high: "bg-success", medium: "bg-warning", low: "bg-danger" };
const BAND_LABEL: Record<Band, string> = { high: "High", medium: "Medium", low: "Low" };

export interface ConfidenceMeterProps {
  /** Score between 0 and 1. */
  value: number;
  label?: string;
  thresholds?: { high: number; medium: number };
}

/** Value plus band label; the bar is decoration, the text carries the meaning. */
export function ConfidenceMeter({ value, label = "Confidence", thresholds }: ConfidenceMeterProps) {
  if (!Number.isFinite(value) || value < 0 || value > 1) {
    throw new RangeError(`confidence must be within 0..1, got ${value}`);
  }
  const band = bandFor(value, thresholds);
  const pct = Math.round(value * 100);
  return (
    <div className="inline-flex items-center gap-2 text-xs">
      <div
        role="meter"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={pct}
        aria-valuetext={`${pct}% (${BAND_LABEL[band]})`}
        className="h-1.5 w-16 overflow-hidden rounded-full bg-surface-alt"
      >
        <div className={cn("h-full", BAND_CLS[band])} style={{ width: `${pct}%` }} />
      </div>
      <span className="tabular-nums text-ink">{pct}%</span>
      <span className="text-ink-muted">{BAND_LABEL[band]}</span>
    </div>
  );
}
