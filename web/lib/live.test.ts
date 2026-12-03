import { describe, expect, it } from "vitest";
import { forecastWindow, nextSession, parseForecast } from "./live";

const AD = {
  round: 23,
  sessions: [
    { kind: "fp1", start: "2026-12-04T09:30:00Z" }, { kind: "fp2", start: "2026-12-04T13:00:00Z" },
    { kind: "fp3", start: "2026-12-05T10:30:00Z" }, { kind: "q", start: "2026-12-05T14:00:00Z" },
    { kind: "race", start: "2026-12-06T13:00:00Z" },
  ],
};
const QA = { round: 22, sessions: [{ kind: "race", start: "2026-11-29T16:00:00Z" }] };

describe("nextSession", () => {
  it("counts down to FP1 before the weekend", () => {
    expect(nextSession([QA, AD], new Date("2026-12-03T12:00:00Z"))).toMatchObject({ round: 23, index: 0, live: false });
  });
  it("marks a running session live", () => {
    expect(nextSession([QA, AD], new Date("2026-12-04T09:50:00Z"))).toMatchObject({ round: 23, index: 0, live: true });
  });
  it("moves on once a session ends", () => {
    expect(nextSession([QA, AD], new Date("2026-12-04T10:31:00Z"))).toMatchObject({ round: 23, index: 1, live: false });
  });
  it("is null after the last session (off-season)", () => {
    expect(nextSession([QA, AD], new Date("2026-12-07T00:00:00Z"))).toBeNull();
  });
});

describe("forecastWindow", () => {
  it("is open within 14 days of the race", () => {
    expect(forecastWindow("2026-12-06", new Date("2026-12-03T00:00:00Z"))).toEqual({ ok: true });
  });
  it("says when the forecast opens for a far race", () => {
    expect(forecastWindow("2027-03-15", new Date("2026-12-03T00:00:00Z"))).toEqual({ ok: false, from: "2027-03-01" });
  });
});

describe("parseForecast", () => {
  it("reads the days asked for", () => {
    const json = { daily: { time: ["2026-12-04", "2026-12-05"], temperature_2m_max: [29.1, 28.4],
      precipitation_probability_max: [0, 5], wind_speed_10m_max: [12, 14], weather_code: [0, 2] } };
    expect(parseForecast(json, ["2026-12-04", "2026-12-05"])).toEqual([
      { day: "2026-12-04", max: 29.1, rain: 0, wind: 12, code: 0 },
      { day: "2026-12-05", max: 28.4, rain: 5, wind: 14, code: 2 },
    ]);
  });
  it("returns nothing for a bad response", () => {
    expect(parseForecast({}, ["2026-12-04"])).toEqual([]);
  });
});
