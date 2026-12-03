// Browser-safe helpers for the Live page: which session is next, and the weather forecast.
export type Sess = { kind: string; start: string };
export const SESSION_MIN: Record<string, number> = { fp1: 60, fp2: 60, fp3: 60, sq: 45, sprint: 60, q: 60, race: 180 };
export const SESSION_LABEL: Record<string, string> = {
  fp1: "Practice 1", fp2: "Practice 2", fp3: "Practice 3", sq: "Sprint qualifying", sprint: "Sprint", q: "Qualifying", race: "Race",
};

/** The first session that hasn't finished yet (live while it runs; null when the season is over), and the
 *  countdown target: the first session that hasn't started, which during a session is the one after it. */
export function nextSession(rounds: { round: number; sessions: Sess[] }[], now: Date):
  { round: number; index: number; live: boolean; target: { round: number; index: number } | null } | null {
  const t = now.getTime();
  const all = rounds.flatMap((r) => r.sessions.map((s, index) => ({ round: r.round, index, s, start: Date.parse(s.start) })));
  const cur = all.find((x) => x.start + (SESSION_MIN[x.s.kind] ?? 60) * 60_000 > t);
  if (!cur) return null;
  const nxt = all.find((x) => x.start > t);
  return { round: cur.round, index: cur.index, live: t >= cur.start, target: nxt ? { round: nxt.round, index: nxt.index } : null };
}

/** on: a session is still to come or running. awaiting-results: unrun rounds exist but all their sessions are over
 *  (the data hasn't caught up). over: no unrun rounds at all. */
export function seasonState(rounds: { round: number; sessions: Sess[] }[], now: Date): "on" | "awaiting-results" | "over" {
  if (!rounds.length) return "over";
  return nextSession(rounds, now) ? "on" : "awaiting-results";
}

/** A calendar date (YYYY-MM-DD) formatted as that date, not shifted by the visitor's zone. */
export const dayLabel = (day: string, o: Intl.DateTimeFormatOptions, locale?: string) =>
  new Intl.DateTimeFormat(locale, { ...o, timeZone: "UTC" }).format(new Date(`${day}T12:00:00Z`));

/** Open-Meteo's standard 16-day daily forecast in UTC days (the session dates are UTC days), asked of this site's
 *  own /wx/forecast/, which Vercel forwards to api.open-meteo.com (vercel-output-config.json): some networks can't
 *  reach Open-Meteo's servers directly. No start/end dates: parseForecast picks the weekend's days out. */
export const forecastUrl = (lat: number, lng: number) =>
  `/wx/forecast/?latitude=${lat}&longitude=${lng}`
  + "&daily=temperature_2m_max,precipitation_probability_max,wind_speed_10m_max,weather_code&timezone=GMT&forecast_days=16";

const DAY = 86_400_000;
const iso = (ms: number) => new Date(ms).toISOString().slice(0, 10);

/** Open-Meteo forecasts 16 days ahead: ok when the race day is within 14 days (a day of margin for sessions that
 *  fall on the next UTC day), else the date it opens. */
export function forecastWindow(raceDay: string, now: Date): { ok: true } | { ok: false; from: string } {
  const race = Date.parse(`${raceDay}T00:00:00Z`);
  return race <= now.getTime() + 14 * DAY ? { ok: true } : { ok: false, from: iso(race - 14 * DAY) };
}

export type Day = { day: string; max: number; rain: number | null; wind: number; code: number };

/** The asked-for days from an Open-Meteo `daily` response; days it doesn't have are dropped. */
export function parseForecast(json: unknown, days: string[]): Day[] {
  const d = (json as { daily?: Record<string, (number | string)[]> })?.daily;
  if (!d?.time) return [];
  return days.flatMap((day) => {
    const i = d.time.indexOf(day);
    return i < 0 ? [] : [{ day, max: Number(d.temperature_2m_max?.[i]), rain: d.precipitation_probability_max?.[i] == null ? null : Number(d.precipitation_probability_max[i]),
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
