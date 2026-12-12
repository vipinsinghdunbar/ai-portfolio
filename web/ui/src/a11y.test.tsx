/**
 * axe on every story in jsdom. jsdom cannot compute colour, so colour-contrast is covered by
 * tokens.test.ts here and by the real-browser gallery check (scripts/axe-gallery.mjs).
 */
import { render } from "@testing-library/react";
import axe from "axe-core";
import { describe, expect, it } from "vitest";
import { stories } from "./stories";

describe("axe: zero serious or critical violations", () => {
  it.each(stories.map((s) => [s.name, s] as const))("%s", async (_name, story) => {
    const { baseElement } = render(<>{story.render()}</>);
    const result = await axe.run(baseElement, { rules: { "color-contrast": { enabled: false } } });
    const bad = result.violations
      .filter((v) => v.impact === "serious" || v.impact === "critical")
      .map((v) => `${v.id}: ${v.help}`);
    expect(bad).toEqual([]);
  });
});

it("the harness does catch violations (control)", async () => {
  const { baseElement } = render(
    <button type="button">
      <svg />
    </button>,
  );
  const result = await axe.run(baseElement);
  expect(result.violations.map((v) => v.id)).toContain("button-name");
});
