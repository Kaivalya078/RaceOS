import { describe, expect, it } from "vitest";
import { dayLabel, forecastUrl, nextSession, seasonState } from "./live";

const AD = {
  round: 23,
  sessions: [
    { kind: "fp1", start: "2026-12-04T09:30:00Z" }, { kind: "fp2", start: "2026-12-04T13:00:00Z" },
    { kind: "race", start: "2026-12-06T13:00:00Z" },
  ],
};

describe("review fixes", () => {
  it("counts down to the next session while one is running", () => {
    expect(nextSession([AD], new Date("2026-12-04T09:50:00Z"))).toMatchObject({ index: 0, live: true, target: { round: 23, index: 1 } });
  });
  it("keeps a long race live for three hours", () => {
    expect(nextSession([AD], new Date("2026-12-06T15:30:00Z"))).toMatchObject({ index: 2, live: true, target: null });
  });
  it("tells a finished finale awaiting results from a real off-season", () => {
    expect(seasonState([AD], new Date("2026-12-07T00:00:00Z"))).toBe("awaiting-results");
    expect(seasonState([], new Date("2026-12-07T00:00:00Z"))).toBe("over");
    expect(seasonState([AD], new Date("2026-12-03T00:00:00Z"))).toBe("on");
  });
  it("labels a forecast day by its calendar date, whatever the visitor's zone", () => {
    expect(dayLabel("2026-12-05", { weekday: "short" }, "en-GB")).toBe("Sat");
    expect(new Intl.DateTimeFormat("en-GB", { weekday: "short", timeZone: "Pacific/Kiritimati" })
      .format(new Date("2026-12-05T12:00:00Z"))).toBe("Sun"); // why a zone-less format is wrong at UTC+14
  });
  it("asks Open-Meteo for its standard 16 UTC days, never a date range it could reject", () => {
    expect(forecastUrl(24.47, 54.6)).toMatch(/^\/wx\/forecast\/\?/); // same origin: Vercel forwards it to Open-Meteo
    expect(forecastUrl(24.47, 54.6)).toContain("timezone=GMT");
    expect(forecastUrl(24.47, 54.6)).toContain("forecast_days=16");
    expect(forecastUrl(24.47, 54.6)).not.toContain("start_date");
  });
});
