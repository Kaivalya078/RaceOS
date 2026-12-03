import { describe, expect, it } from "vitest";
import { career, headToHead, shortestPath, type Graph, type Row } from "./h2h";

const A: Row[] = [[2020, 1, "01-a", "mercedes", 1, 1, 25, 1], [2020, 2, "02-b", "mercedes", null, 3, 0, 0],
  [2020, 3, "03-c", "mercedes", null, null, 0, 0], [2021, 1, "01-a", "mercedes", 2, 2, 18, 0]];
const B: Row[] = [[2020, 1, "01-a", "mercedes", 3, 2, 15, 0], [2020, 2, "02-b", "mercedes", 5, 1, 10, 0],
  [2020, 3, "03-c", "mercedes", null, 4, 0, 0], [2021, 1, "01-a", "red-bull", 1, 1, 25, 1], [2021, 2, "02-b", "red-bull", 1, 1, 25, 1]];

describe("headToHead", () => {
  it("scores finishes: classified beats a retirement, two retirements score nothing", () => {
    const h = headToHead(A, B);
    expect(h.shared).toBe(4);
    expect(h.finish).toEqual([1, 2]);
    expect(h.quali).toEqual([1, 2]);
  });
  it("counts the teammate races separately", () => {
    expect(headToHead(A, B).mates).toEqual({ races: 3, finish: [1, 1], quali: [1, 1] });
  });
  it("lists shared races newest first", () => {
    expect(headToHead(A, B).rows.map((r) => `${r.year}-${r.round}`)).toEqual(["2021-1", "2020-3", "2020-2", "2020-1"]);
  });
});

describe("career", () => {
  it("adds up starts, wins, podiums, poles, points and titles", () => {
    expect(career(A, [2020])).toEqual({ starts: 4, wins: 1, podiums: 2, poles: 1, points: 43, titles: 1 });
  });
});

const G: Graph = { ids: ["a", "b", "c", "d"], teams: ["ferrari", "lotus"],
  adj: [[[1, 1960, 0]], [[0, 1960, 0], [2, 1965, 1]], [[1, 1965, 1]], []] };

describe("shortestPath", () => {
  it("finds the chain of teammates with each link's team and season", () => {
    expect(shortestPath(G, "a", "c")).toEqual([{ id: "a", year: null, team: null },
      { id: "b", year: 1960, team: "ferrari" }, { id: "c", year: 1965, team: "lotus" }]);
  });
  it("returns null when no chain exists or a driver is unknown", () => {
    expect(shortestPath(G, "a", "d")).toBeNull();
    expect(shortestPath(G, "a", "zz")).toBeNull();
  });
  it("is a chain of one for the same driver", () => {
    expect(shortestPath(G, "b", "b")).toEqual([{ id: "b", year: null, team: null }]);
  });
});
