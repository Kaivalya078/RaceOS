import { describe, expect, it } from "vitest";
import { clashes } from "./hopium";
import { forecastWindow, parseForecast } from "./live";

describe("small fixes", () => {
  it("finds positions picked for two cars in the same session", () => {
    expect(clashes([1, 1, 4, null, null])).toEqual([1]);
    expect(clashes([1, 2, null])).toEqual([]);
  });
  it("keeps a missing rain chance missing, not 0%", () => {
    const json = { daily: { time: ["2026-12-04"], temperature_2m_max: [29], precipitation_probability_max: [null],
      wind_speed_10m_max: [12], weather_code: [0] } };
    expect(parseForecast(json, ["2026-12-04"])[0].rain).toBeNull();
  });
  it("opens the forecast 14 days out, leaving a day of margin for late-night sessions", () => {
    expect(forecastWindow("2026-12-17", new Date("2026-12-03T00:00:00Z"))).toEqual({ ok: true });
    expect(forecastWindow("2026-12-18", new Date("2026-12-03T00:00:00Z"))).toEqual({ ok: false, from: "2026-12-04" });
  });
});
