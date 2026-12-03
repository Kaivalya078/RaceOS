import { describe, expect, it } from "vitest";
import { finishTone } from "./history";

describe("finishTone", () => {
  it("marks wins, podiums and non-finishes", () => {
    expect([finishTone("1"), finishTone("3"), finishTone("4"), finishTone("DNF"), finishTone(null)])
      .toEqual(["win", "pod", "", "mut", ""]);
  });
  it("does not treat 10th as a podium", () => {
    expect(finishTone("10")).toBe("");
  });
});
