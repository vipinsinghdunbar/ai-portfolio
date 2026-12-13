import { ErrorState, PageHeader, Skeleton, StatusBadge } from "@portfolio/ui";
import { useEffect, useState } from "react";
import { onboardingApi, type ApiError, type Me, type Onboarding } from "../api";
import { countryName } from "../countries";
import { asApiError, type Load } from "../shell";
import { ONBOARDING_BADGE } from "./OnboardingList";
import { SamplesStep } from "./SamplesStep";

export const STEPS = ["Samples", "Mapping", "Validation", "Approval", "Export & drift"] as const;

export interface WorkspaceProps {
  id: string;
  me: Me | null;
  onAuthError: (e: ApiError) => void;
}

/** The onboarding workspace: stepper plus the current step (only Samples exists so far). */
export function Workspace({ id, me, onAuthError }: WorkspaceProps) {
  const [load, setLoad] = useState<Load<Onboarding>>({ state: "loading" });
  const [epoch, setEpoch] = useState(0);

  useEffect(() => {
    let live = true;
    onboardingApi.get(id).then(
      (data) => live && setLoad({ state: "ok", data }),
      (e: unknown) => {
        if (!live) return;
        const err = asApiError(e);
        if (err.status === 401 || err.status === 403) onAuthError(err);
        else setLoad({ state: "error", error: err });
      },
    );
    return () => {
      live = false;
    };
  }, [id, epoch, onAuthError]);

  if (load.state === "loading") return <Skeleton className="h-40 w-full" label="Loading onboarding" />;
  if (load.state === "error") {
    const err = load.error;
    return (
      <ErrorState
        message={err.status === 404 ? "This onboarding does not exist or was removed." : err.message}
        hint={err.status === 404 ? "Go back to the list of onboardings." : undefined}
        requestId={err.requestId}
        onRetry={err.status === 404 ? undefined : () => setEpoch((n) => n + 1)}
      />
    );
  }
  const item = load.data;
  return (
    <>
      <p className="mb-1 text-sm">
        <a className="text-primary underline" href="#/onboardings">
          Onboardings
        </a>{" "}
        / {item.partner_name}
      </p>
      <PageHeader
        title={item.partner_name}
        description={`${countryName(item.country)} · ${item.doc_types.map((d) => (d === "invoice" ? "Invoice" : "Credit note")).join(", ")}`}
        action={<StatusBadge {...ONBOARDING_BADGE[item.status]} />}
      />
      <nav aria-label="Onboarding steps" className="mb-4">
        <ol className="flex flex-wrap gap-2">
          {STEPS.map((step, i) => (
            <li
              key={step}
              aria-current={i === 0 ? "step" : undefined}
              className={
                i === 0
                  ? "rounded-control border border-primary px-2 py-1 font-semibold text-primary"
                  : "rounded-control border border-border px-2 py-1 text-ink-muted"
              }
            >
              {i + 1} {step}
              <span className="sr-only">{i === 0 ? " (current step)" : " (not started)"}</span>
            </li>
          ))}
        </ol>
      </nav>
      <SamplesStep onboarding={item} me={me} onAuthError={onAuthError} />
    </>
  );
}
