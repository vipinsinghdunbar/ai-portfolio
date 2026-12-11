import { describe, expect, it } from "vitest";

import { UI_VERSION } from "./index";

describe("ui package skeleton (F0-1)", () => {
  it("exposes a version", () => {
    expect(UI_VERSION).toBe("0.0.0");
  });
});
