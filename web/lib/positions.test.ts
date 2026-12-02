import { describe, expect, it } from "vitest";
import type { Laps, ResultRow } from "./data";
import { gainedLost, positionsByLap } from "./positions";

const row = (code: string, pos: number, grid: number, classified = String(pos)): ResultRow => ({
  code, name: code, team: "T", color: "#fff", pos, classified, grid, status: "Finished",
  time: null, pts: null, q1: null, q2: null, q3: null,
});

describe("positionsByLap", () => {
  it("keeps lap order per driver", () => {
    const laps = {
      driver: ["VER", "NOR", "VER", "NOR", "VER"],
      lap: [2, 1, 1, 2, 3],
      position: [2, 1, 1, 2, 1],
    } as unknown as Laps;
    expect(positionsByLap(laps)).toEqual({ VER: [1, 2, 1], NOR: [1, 2] });
  });
});

describe("gainedLost", () => {
  it("treats a pit-lane start (grid 0) as last of the starters", () => {
    const rows = Array.from({ length: 20 }, (_, i) => row(`D${i + 1}`, i + 1, i + 1));
    rows[11] = row("PIT", 12, 0);
    const out = gainedLost(rows);
    expect(out[0]).toMatchObject({ code: "PIT", delta: 8 });
    expect(out.map((d) => d.delta)).toEqual([...out.map((d) => d.delta)].sort((a, b) => b - a));
  });

  it("leaves out drivers who were not classified", () => {
    const rows = [row("A", 1, 2), row("B", 2, 1, "R")];
    expect(gainedLost(rows).map((d) => d.code)).toEqual(["A"]);
  });
});
