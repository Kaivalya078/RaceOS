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
    expect(positionsByLap(laps)).toEqual({ VER: [[1, 1], [2, 2], [3, 1]], NOR: [[1, 1], [2, 2]] });
  });

  it("keeps each position on its own lap when one is missing", () => {
    const laps = { driver: ["VER", "VER", "VER"], lap: [1, 2, 3], position: [3, null, 1] } as unknown as Laps;
    expect(positionsByLap(laps)).toEqual({ VER: [[1, 3], [3, 1]] });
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

  it("does not count a driver who did not start (W) as a starter", () => {
    const rows = Array.from({ length: 19 }, (_, i) => row(`D${i + 1}`, i + 1, i + 1));
    rows[11] = row("PIT", 12, 0);
    rows.push({ ...row("DNS", 0, 0, "W"), pos: null });
    expect(gainedLost(rows)[0]).toMatchObject({ code: "PIT", grid: 19, delta: 7 });
  });

  it("leaves out drivers who were not classified", () => {
    const rows = [row("A", 1, 2), row("B", 2, 1, "R")];
    expect(gainedLost(rows).map((d) => d.code)).toEqual(["A"]);
  });
});
