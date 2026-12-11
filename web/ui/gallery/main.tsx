import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { stories } from "../src/stories";
import "./gallery.css";

/** Every story, once per theme. `?theme=dark` renders the dark tokens; `?story=Name` one story. */
function Gallery() {
  const params = new URLSearchParams(window.location.search);
  const only = params.get("story");
  document.documentElement.classList.toggle("dark", params.get("theme") === "dark");
  return (
    <div className="flex flex-col gap-8 bg-surface p-6 text-ink">
      <h1 className="text-lg font-semibold">Portfolio UI gallery (sample data)</h1>
      {stories
        .filter((s) => !only || s.name === only)
        .map((s) => (
          <section key={s.name} aria-label={s.name} className="flex flex-col gap-2">
            <h2 className="text-sm font-semibold text-ink-muted">{s.name}</h2>
            {s.render()}
          </section>
        ))}
    </div>
  );
}

const root = document.getElementById("root");
if (!root) throw new Error("#root missing");
createRoot(root).render(
  <StrictMode>
    <Gallery />
  </StrictMode>,
);
