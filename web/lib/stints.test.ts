import { describe, expect, it } from "vitest";
import type { Laps } from "./data";
import { degradation, pitStops, stints } from "./stints";

// [driver, lap, time, compound, tyre_age, stint, pit_in, pit_out, track_status]
type Row = [string, number, number | null, string | null, number | null, number | null, number | null, number | null, string];
const laps = (rows: Row[]): Laps => ({
  driver: rows.map((r) => r[0]), lap: rows.map((r) => r[1]), time: rows.map((r) => r[2]),
  compound: rows.map((r) => r[3]), tyre_age: rows.map((r) => r[4]), stint: rows.map((r) => r[5]),
  pit_in: rows.map((r) => r[6]), pit_out: rows.map((r) => r[7]), track_status: rows.map((r) => r[8]),
  s1: rows.map(() => null), s2: rows.map(() => null), s3: rows.map(() => null),
  position: rows.map(() => null), valid: rows.map(() => true),
});

const race = laps([
  ["VER", 1, 95, "SOFT", 1, 1, null, null, "1"],
  ["VER", 2, 90, "SOFT", 2, 1, 1000, null, "1"],
  ["VER", 3, 110, "MEDIUM", 1, 2, null, 1022.5, "1"],
  ["VER", 4, 89, "MEDIUM", 2, 2, 1200, null, "1"],
  ["VER", 5, 108, "HARD", 1, 3, null, null, "1"],
  ["VER", 6, 88, "HARD", 2, 3, null, null, "1"],
  ["NOR", 2, 91, "SOFT", 2, 1, null, null, "1"],
  ["NOR", 3, 99, "SOFT", 3, 1, null, null, "4"],
]);

describe("stints", () => {
  it("splits S→M→H into three stints with lap ranges", () => {
    expect(stints(race).filter((s) => s.code === "VER")).toEqual([
      { code: "VER", stint: 1, compound: "SOFT", from: 1, to: 2 },
      { code: "VER", stint: 2, compound: "MEDIUM", from: 3, to: 4 },
      { code: "VER", stint: 3, compound: "HARD", from: 5, to: 6 },
    ]);
  });
});

describe("pitStops", () => {
  it("takes duration from pit_in to the next lap's pit_out, null when missing", () => {
    expect(pitStops(race)).toEqual([
      { code: "VER", lap: 2, duration_s: 22.5 },
      { code: "VER", lap: 4, duration_s: null },
    ]);
  });
});

describe("degradation", () => {
  it("excludes pit laps, lap 1 and neutralised laps", () => {
    expect(degradation(race, "SOFT")).toEqual([{ tyreAge: 2, median: 91, n: 1 }]);
    expect(degradation(race, "MEDIUM")).toEqual([]);
    expect(degradation(race, "HARD")).toEqual([{ tyreAge: 1, median: 108, n: 1 }, { tyreAge: 2, median: 88, n: 1 }]);
  });
});

describe("pitStops edge cases", () => {
  it("leaves out red-flag stops and a pit entry on the last lap", () => {
    const l = laps([
      ["LEC", 10, 95, "MEDIUM", 10, 1, 1000, null, "1"],    // normal stop
      ["LEC", 11, 110, "HARD", 1, 2, null, 1022.5, "1"],
      ["LEC", 12, 95, "HARD", 2, 2, 2000, null, "15"],     // in under the red flag
      ["LEC", 13, 900, "HARD", 3, 2, null, 3500, "5"],     // out after the restart, 25 min later
      ["LEC", 14, 91, "HARD", 4, 2, 5000, null, "1"],      // retired into the pits on the last lap it ran
    ]);
    expect(pitStops(l)).toEqual([{ code: "LEC", lap: 10, duration_s: 22.5 }]);
  });
});
