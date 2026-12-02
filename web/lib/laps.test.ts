import { describe, expect, it } from "vitest";
import type { Laps } from "./data";
import { bestLaps, lapDelta } from "./laps";

type Row = [string, number, number | null, number | null, number | null, number | null, boolean];
const laps = (rows: Row[]): Laps => ({
  driver: rows.map((r) => r[0]), lap: rows.map((r) => r[1]), time: rows.map((r) => r[2]),
  s1: rows.map((r) => r[3]), s2: rows.map((r) => r[4]), s3: rows.map((r) => r[5]), valid: rows.map((r) => r[6]),
  compound: rows.map(() => null), tyre_age: rows.map(() => null), stint: rows.map(() => null),
  pit_in: rows.map(() => null), pit_out: rows.map(() => null), position: rows.map(() => null),
  track_status: rows.map(() => null),
});

describe("bestLaps", () => {
  it("builds the theoretical best from each driver's best sectors on different laps", () => {
    const out = bestLaps(laps([
      ["VER", 1, 81.9, 30.1, 31.4, 20.4, true],
      ["VER", 2, 81.8, 30.3, 31.2, 20.3, true],
    ]));
    expect(out[0].code).toBe("VER");
    expect(out[0].best).toBe(81.8);
    expect(out[0].theoretical).toBeCloseTo(81.6, 6);
  });

  it("ignores invalid laps", () => {
    const out = bestLaps(laps([
      ["NOR", 1, 80.0, 29.0, 30.0, 21.0, false],
      ["NOR", 2, 82.0, 30.0, 31.0, 21.0, true],
    ]));
    expect(out[0].best).toBe(82.0);
    expect(out[0].s1).toBe(30.0);
  });
});

describe("lapDelta", () => {
  it("compares only laps both drivers completed (b minus a)", () => {
    const out = lapDelta(laps([
      ["VER", 1, 90, null, null, null, true], ["VER", 2, 85, null, null, null, true], ["VER", 3, 84, null, null, null, true],
      ["NOR", 1, 91, null, null, null, true], ["NOR", 3, 84.5, null, null, null, true],
    ]), "VER", "NOR");
    expect(out).toEqual([{ lap: 1, delta: 1 }, { lap: 3, delta: 0.5 }]);
  });
});
