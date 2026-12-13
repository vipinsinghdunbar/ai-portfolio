import { AppShell, ErrorState } from "@portfolio/ui";
import { useCallback, useEffect, useState } from "react";
import { whoami, type ApiError, type Me } from "./api";
import { OnboardingList } from "./pages/OnboardingList";
import { SignIn } from "./pages/SignIn";
import { Workspace } from "./pages/Workspace";
import { NAV, UserMenu } from "./shell";

export type OnboardingRoute = { page: "list" } | { page: "workspace"; id: string };

export function parseOnboardingRoute(hash: string): OnboardingRoute {
  const m = /^#\/onboardings\/([^/]+)/.exec(hash);
  return m?.[1] ? { page: "workspace", id: decodeURIComponent(m[1]) } : { page: "list" };
}

/** Onboardings list (S1), new onboarding (S2) and the workspace's samples step (S3). */
export function OnboardingApp({ hash }: { hash: string }) {
  const route = parseOnboardingRoute(hash);
  const [me, setMe] = useState<Me | null>(null);
  const [epoch, setEpoch] = useState(0);
  const [authError, setAuthError] = useState<ApiError | null>(null);
  const reload = useCallback(() => {
    setAuthError(null);
    setEpoch((n) => n + 1);
  }, []);

  useEffect(() => {
    whoami().then(setMe, () => setMe(null));
  }, [epoch]);

  /** Pages report errors here; 401/403 become the sign-in panel, the rest stay on the page. */
  const onAuthError = useCallback((e: ApiError) => setAuthError(e), []);

  let body;
  if (authError) {
    body = (
      <SignIn
        reason={authError.status === 401 ? "You are not signed in." : `Not allowed: ${authError.message}`}
        onSignedIn={reload}
      />
    );
  } else if (route.page === "list") {
    body = <OnboardingList key={epoch} me={me} onAuthError={onAuthError} />;
  } else if (route.page === "workspace") {
    body = <Workspace key={`${route.id}#${epoch}`} id={route.id} me={me} onAuthError={onAuthError} />;
  } else {
    body = <ErrorState message="Page not found." />;
  }

  return (
    <AppShell
      product="Onboarding Copilot"
      environment="demo"
      nav={NAV("onboardings")}
      user={<UserMenu me={me} onChange={reload} />}
    >
      {body}
    </AppShell>
  );
}
