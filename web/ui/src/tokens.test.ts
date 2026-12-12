import { describe, expect, it } from "vitest";
import { contrast, darkTokens, lightTokens, luminance, type TokenName } from "./tokens";

// [foreground, background, minimum] — text 4.5:1, UI components 3:1 (WCAG 2.2 AA).
const PAIRS: Array<[TokenName, TokenName, number]> = [
  ["ink", "surface", 4.5],
  ["ink", "surfaceAlt", 4.5],
  ["inkMuted", "surface", 4.5],
  ["inkMuted", "surfaceAlt", 4.5],
  ["primary", "surface", 4.5],
  ["primary", "surfaceAlt", 4.5],
  ["primaryInk", "primary", 4.5],
  ["success", "surface", 4.5],
  ["success", "surfaceAlt", 4.5],
  ["warning", "surface", 4.5],
  ["warning", "surfaceAlt", 4.5],
  ["danger", "surface", 4.5],
  ["danger", "surfaceAlt", 4.5],
  // environment badges: text-surface on a status colour
  ["surface", "warning", 4.5],
  ["surface", "danger", 4.5],
];

describe.each([
  ["light", lightTokens],
  ["dark", darkTokens],
] as const)("%s tokens", (_mode, t) => {
  it.each(PAIRS)("%s on %s meets %s:1", (fg, bg, min) => {
    expect(contrast(t[fg], t[bg])).toBeGreaterThanOrEqual(min);
  });
});

describe("colour maths", () => {
  it("matches the WCAG reference values", () => {
    expect(contrast("#000000", "#ffffff")).toBeCloseTo(21, 5);
    expect(contrast("#ffffff", "#ffffff")).toBe(1);
    expect(luminance("#ffffff")).toBeCloseTo(1, 5);
  });

  it("rejects malformed colours", () => {
    expect(() => luminance("red")).toThrow(/rrggbb/);
  });

  it("styles.css carries the same values", async () => {
    const { readFileSync } = await import("node:fs");
    const { join } = await import("node:path");
    const css = readFileSync(join(process.cwd(), "src/styles.css"), "utf8").toLowerCase();
    for (const v of [...Object.values(lightTokens), ...Object.values(darkTokens)]) {
      expect(css).toContain(v);
    }
  });
});
