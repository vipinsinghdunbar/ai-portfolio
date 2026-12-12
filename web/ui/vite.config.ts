import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

/** Builds the component gallery (gallery/) used for visual review and the browser axe check. */
export default defineConfig({
  root: "gallery",
  plugins: [react(), tailwindcss()],
  build: { outDir: "../dist-gallery", emptyOutDir: true },
});
