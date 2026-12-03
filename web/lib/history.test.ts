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

import { matchDriver } from "./filter";
import type { HDriverRow } from "./history";

const kimi: HDriverRow = { id: "kimi-raikkonen", name: "Kimi Räikkönen", nat: "Finnish", cc: null, from: 2001, to: 2021, starts: 349, wins: 21, titles: 1 };
const row80s: HDriverRow = { id: "x", name: "X Y", nat: "British", cc: null, from: 1978, to: 1982, starts: 10, wins: 0, titles: 0 };

describe("matchDriver", () => {
  it("finds a name without its accents", () => {
    expect(matchDriver(kimi, { q: "raikkonen", decade: null, nat: null })).toBe(true);
  });
  it("matches a decade the career overlaps", () => {
    expect(matchDriver(row80s, { q: "", decade: 1980, nat: null })).toBe(true);
    expect(matchDriver(row80s, { q: "", decade: 1990, nat: null })).toBe(false);
  });
  it("filters by nationality", () => {
    expect(matchDriver(kimi, { q: "", decade: null, nat: "British" })).toBe(false);
  });
});

import { neighbours } from "./history";

describe("neighbours", () => {
  it("gives the previous and next season", () => {
    expect(neighbours([1950, 1951, 1952], 1951)).toEqual([1950, 1952]);
  });
  it("has no previous for the first season and no next for the latest", () => {
    expect(neighbours([1950, 1951], 1950)).toEqual([null, 1951]);
    expect(neighbours([1950, 1951], 1951)).toEqual([1950, null]);
  });
});
