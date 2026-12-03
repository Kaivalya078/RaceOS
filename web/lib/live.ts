// Browser-safe helpers for the Live page: which session is next, and the weather forecast.
export type Sess = { kind: string; start: string };
export const SESSION_MIN: Record<string, number> = { fp1: 60, fp2: 60, fp3: 60, sq: 45, sprint: 60, q: 60, race: 120 };
export const SESSION_LABEL: Record<string, string> = {
  fp1: "Practice 1", fp2: "Practice 2", fp3: "Practice 3", sq: "Sprint qualifying", sprint: "Sprint", q: "Qualifying", race: "Race",
};

/** The first session that hasn't finished yet; live while it runs; null when the season is over. */
export function nextSession(rounds: { round: number; sessions: Sess[] }[], now: Date):
  { round: number; index: number; live: boolean } | null {
  const t = now.getTime();
  for (const r of rounds)
    for (const [index, s] of r.sessions.entries()) {
      const start = Date.parse(s.start);
      if (start + (SESSION_MIN[s.kind] ?? 60) * 60_000 > t) return { round: r.round, index, live: t >= start };
    }
  return null;
}

const DAY = 86_400_000;
const iso = (ms: number) => new Date(ms).toISOString().slice(0, 10);

/** Open-Meteo forecasts 16 days ahead: ok when the race day is within 15 days, else the date it opens. */
export function forecastWindow(raceDay: string, now: Date): { ok: true } | { ok: false; from: string } {
  const race = Date.parse(`${raceDay}T00:00:00Z`);
  return race <= now.getTime() + 15 * DAY ? { ok: true } : { ok: false, from: iso(race - 15 * DAY) };
}

export type Day = { day: string; max: number; rain: number; wind: number; code: number };

/** The asked-for days from an Open-Meteo `daily` response; days it doesn't have are dropped. */
export function parseForecast(json: unknown, days: string[]): Day[] {
  const d = (json as { daily?: Record<string, (number | string)[]> })?.daily;
  if (!d?.time) return [];
  return days.flatMap((day) => {
    const i = d.time.indexOf(day);
    return i < 0 ? [] : [{ day, max: Number(d.temperature_2m_max?.[i]), rain: Number(d.precipitation_probability_max?.[i]),
      wind: Number(d.wind_speed_10m_max?.[i]), code: Number(d.weather_code?.[i]) }];
  });
}

/** WMO weather code → short words. */
export function weatherWord(code: number): string {
  if (code === 0) return "Clear";
  if (code <= 2) return "Partly cloudy";
  if (code === 3) return "Cloudy";
  if (code <= 48) return "Fog";
  if (code <= 67 || (code >= 80 && code <= 82)) return "Rain";
  if (code <= 77 || code === 85 || code === 86) return "Snow";
  return "Storms";
}
