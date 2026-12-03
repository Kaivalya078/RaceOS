import { describe, expect, it } from "vitest";
import { replayDrivers } from "./compare";

const summary = {
  drivers: [
    { code: "RUS", name: "George Russell", team: "Mercedes", color: "#27F4D2", fastest: true },
    { code: "ANT", name: "Kimi Antonelli", team: "Mercedes", color: "#27F4D2", fastest: true },
    { code: "STR", name: "Lance Stroll", team: "Aston Martin", color: "#229971", fastest: false },
  ],
  results: [{ code: "ANT", pos: 1, name: "Kimi Antonelli" }, { code: "RUS", pos: 2, name: "George Russell" },
    { code: "STR", pos: null, name: "Lance Stroll" }],
};

describe("replayDrivers", () => {
  it("lists drivers with a fastest lap, in finishing order", () => {
    expect(replayDrivers(summary as never).map((d) => d.code)).toEqual(["ANT", "RUS"]);
  });
  it("carries name and colour for the picker", () => {
    expect(replayDrivers(summary as never)[0]).toEqual({ code: "ANT", name: "Kimi Antonelli", color: "#27F4D2" });
  });
});
