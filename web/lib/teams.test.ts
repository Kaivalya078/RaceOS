import { describe, expect, it } from "vitest";
import { teamStyle } from "./teams";

describe("teamStyle", () => {
  it("knows the 2026 grid", () => {
    expect(teamStyle("mercedes")).toEqual({ color: "#27F4D2", text: "#000", code: "MER" });
    expect(teamStyle("ferrari").code).toBe("FER");
    expect(teamStyle("ferrari").text).toBe("#fff");
  });
  it("falls back to grey and a generated code for unknown teams", () => {
    expect(teamStyle("kurtis-kraft", "Kurtis Kraft")).toMatchObject({ color: "#5a5f66", code: "KUR" });
  });
  it("handles no team", () => {
    expect(teamStyle(null)).toMatchObject({ color: "#5a5f66", code: "" });
  });
});

import { seriesColour } from "./teams";

describe("seriesColour", () => {
  it("uses the team colour, lighter for the second car", () => {
    expect(seriesColour("mercedes", 0)).toBe("#27F4D2");
    expect(seriesColour("mercedes", 1)).toContain("color-mix");
    expect(seriesColour("mercedes", 1)).toContain("#27F4D2");
    expect(seriesColour(null, 0)).toBe("#5a5f66");
  });
});
