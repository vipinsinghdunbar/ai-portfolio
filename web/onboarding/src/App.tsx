import { useEffect, useState } from "react";
import { LabelsApp } from "./LabelsApp";
import { OnboardingApp } from "./OnboardingApp";

export { parseRoute } from "./LabelsApp";

/** The current route hash. In-page anchors (the skip link's #main) do not change the route. */
function useRouteHash(): string {
  const read = () => (window.location.hash.startsWith("#/") || !window.location.hash ? window.location.hash : null);
  const [hash, setHash] = useState(() => read() ?? "");
  useEffect(() => {
    const onChange = () => {
      const next = read();
      if (next !== null) setHash(next);
    };
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return hash;
}

export function App() {
  const hash = useRouteHash();
  return hash.startsWith("#/labels") ? <LabelsApp hash={hash} /> : <OnboardingApp hash={hash} />;
}
