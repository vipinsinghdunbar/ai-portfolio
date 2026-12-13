import { AppShell, ErrorState, Skeleton } from "@portfolio/ui";
import { NAV, UserMenu, asApiError, type Load } from "./shell";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api, canDecide, whoami, type LabelDetail, type LabelSummary, type Me } from "./api";
import { LabelList } from "./pages/LabelList";
import { LabelReview } from "./pages/LabelReview";
import { SignIn } from "./pages/SignIn";

type Route = { page: "list" } | { page: "review"; id: string };

export function parseRoute(hash: string): Route {
  const m = /^#\/labels\/(.+)$/.exec(hash);
  return m?.[1] ? { page: "review", id: decodeURIComponent(m[1]) } : { page: "list" };
}

/** Gold-label review (P1-D3), under #/labels. */
export function LabelsApp({ hash }: { hash: string }) {
  const route = useMemo(() => parseRoute(hash), [hash]);
  const [me, setMe] = useState<Me | null>(null);
  const [result, setResult] = useState<{ key: string; load: Load<LabelSummary[] | LabelDetail> } | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [epoch, setEpoch] = useState(0);
  const reload = useCallback(() => setEpoch((n) => n + 1), []);
  const key = `${route.page === "list" ? "list" : route.id}#${epoch}`;

  useEffect(() => {
    whoami().then(setMe, () => setMe(null));
  }, [epoch]);

  useEffect(() => {
    let live = true;
    const fetcher: Promise<LabelSummary[] | LabelDetail> =
      route.page === "list" ? api.listLabels() : api.getLabel(route.id);
    fetcher.then(
      (data) => live && setResult({ key, load: { state: "ok", data } }),
      (e: unknown) => live && setResult({ key, load: { state: "error", error: asApiError(e) } }),
    );
    return () => {
      live = false;
    };
  }, [route, key]);

  const current: Load<LabelSummary[] | LabelDetail> =
    result && result.key === key ? result.load : { state: "loading" };
  const list: Load<LabelSummary[]> | null =
    route.page === "list" && current.state === "ok" ? { state: "ok", data: current.data as LabelSummary[] } : null;
  const detail: Load<LabelDetail> =
    route.page === "review" && current.state === "ok"
      ? { state: "ok", data: current.data as LabelDetail }
      : { state: "loading" };

  const decide = async (decision: "approved" | "rejected", note?: string) => {
    if (detail.state !== "ok") return;
    setBusy(true);
    setNotice(null);
    try {
      await api.decide(detail.data.template_id, { decision, gold_sha256: detail.data.gold_sha256, note });
      setNotice(`${detail.data.template_id} ${decision}.`);
    } catch (e) {
      setNotice(`Not saved: ${asApiError(e).message}`);
    } finally {
      setBusy(false);
      reload();
    }
  };

  let body;
  if (current.state === "loading") {
    body = <Skeleton className="h-40 w-full" label="Loading gold labels" />;
  } else if (current.state === "error") {
    const err = current.error;
    body =
      err.status === 401 || err.status === 403 ? (
        <SignIn
          reason={err.status === 401 ? "You are not signed in." : `Not allowed: ${err.message}`}
          onSignedIn={reload}
        />
      ) : (
        <ErrorState message={err.message} requestId={err.requestId} onRetry={reload} />
      );
  } else if (list?.state === "ok") {
    body = <LabelList rows={list.data} />;
  } else if (detail.state === "ok") {
    body = <LabelReview detail={detail.data} canDecide={canDecide(me)} busy={busy} onDecide={decide} />;
  }

  return (
    <AppShell
      product="Onboarding Copilot"
      environment="demo"
      nav={NAV("labels")}
      user={<UserMenu me={me} onChange={reload} />}
    >
      <div role="status" aria-live="polite" className="mb-2 min-h-5">
        {notice}
      </div>
      {body}
    </AppShell>
  );
}
