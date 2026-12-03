"use client";
import { useEffect, useState, useSyncExternalStore } from "react";
import Flag from "@/components/Flag";
import { forecastWindow, nextSession, parseForecast, SESSION_LABEL, weatherWord, type Day, type Sess } from "@/lib/live";

export type WRound = { round: number; name: string; slug: string; cc: string | null; circuit: string; lat: number; lng: number;
  date: string; sessions: Sess[] };
export type Podium = { round: number; name: string; slug: string; top: { id: string; name: string; cc: string | null }[] };

// One shared one-second clock; the server snapshot is null so the static HTML shows no live numbers.
let now = Date.now();
const subs = new Set<() => void>();
let timer: ReturnType<typeof setInterval> | undefined;
function subscribe(cb: () => void) {
  subs.add(cb);
  timer ??= setInterval(() => { now = Date.now(); subs.forEach((f) => f()); }, 1000);
  return () => { subs.delete(cb); if (!subs.size) { clearInterval(timer); timer = undefined; } };
}
const useNow = () => useSyncExternalStore(subscribe, () => now, () => null);

const pad = (n: number) => String(n).padStart(2, "0");
const local = (iso: string, o: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat(undefined, o).format(new Date(iso));
const utc = (iso: string, o: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat("en-GB", { ...o, timeZone: "UTC" }).format(new Date(iso));

/** Next race weekend: countdown, every session in the visitor's timezone, weather. Off-season: last podium. */
export default function Weekend({ year, rounds, podium }: { year: number; rounds: WRound[]; podium: Podium | null }) {
  const t = useNow();
  const next = t == null ? null : nextSession(rounds, new Date(t));
  if (t != null && !next) return <OffSeason year={year} podium={podium} />;
  const r = next ? rounds.find((x) => x.round === next.round)! : rounds[0];
  if (!r) return <OffSeason year={year} podium={podium} />;
  const target = next ? r.sessions[next.index] : null;
  const left = target && t != null ? Math.max(0, Date.parse(target.start) - t) : null;
  const fmt = t == null ? utc : local;
  const zone = t == null ? "UTC" : local(r.sessions[0]?.start ?? r.date, { timeZoneName: "short" }).split(" ").pop();

  return (
    <>
      <div className="panel weekend">
        <div className="k"><Flag cc={r.cc} />Round {r.round} · {r.circuit}</div>
        <h2 className="wk-name"><a href={`/${year}/${r.slug}/`}>{r.name}</a></h2>
        {next?.live ? <div className="cd-live">{SESSION_LABEL[target!.kind]} is on now</div> : (
          <div className="cd" aria-live="off">
            {[[86_400_000, "days"], [3_600_000, "hrs"], [60_000, "min"], [1000, "sec"]].map(([ms, w], i, a) => (
              <span key={w}><b>{left == null ? "--" : pad(Math.floor((left % (i ? (a[i - 1][0] as number) : Infinity)) / (ms as number)))}</b>
                <small>{w}</small></span>
            ))}
          </div>
        )}
        {target && <div className="k">{next?.live ? "" : `until ${SESSION_LABEL[target.kind]}`}</div>}
        <table className="ses">
          <thead><tr><th>Session</th><th className="n">Your time ({zone})</th></tr></thead>
          <tbody>
            {r.sessions.map((s, i) => (
              <tr key={s.kind} className={next?.round === r.round && i === next.index ? "now" : undefined}>
                <td>{SESSION_LABEL[s.kind] ?? s.kind}{next?.live && i === next.index && <span className="tag live-tag">Live now</span>}</td>
                <td className="n" suppressHydrationWarning>
                  {fmt(s.start, { weekday: "short", day: "numeric", month: "short" })} · {fmt(s.start, { hour: "2-digit", minute: "2-digit" })}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {t != null && <Weather key={r.round} r={r} />}
    </>
  );
}

function Weather({ r }: { r: WRound }) {
  const [days, setDays] = useState<Day[] | "error" | null>(null);
  const dates = [...new Set(r.sessions.map((s) => s.start.slice(0, 10)))];
  const win = forecastWindow(r.date, new Date());
  useEffect(() => {
    if (!win.ok || !dates.length) return;
    const url = `https://api.open-meteo.com/v1/forecast?latitude=${r.lat}&longitude=${r.lng}`
      + "&daily=temperature_2m_max,precipitation_probability_max,wind_speed_10m_max,weather_code"
      + `&timezone=auto&start_date=${dates[0]}&end_date=${dates.at(-1)}`;
    fetch(url, { signal: AbortSignal.timeout(8000) }).then((x) => (x.ok ? x.json() : Promise.reject())).then((j) => setDays(parseForecast(j, dates)))
      .catch(() => setDays("error"));
  }, [r.lat, r.lng, win.ok, dates.join()]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="panel">
      <div className="k">Weather at {r.circuit}</div>
      {!win.ok ? <p className="mut">The forecast opens on {local(`${win.from}T12:00:00Z`, { day: "numeric", month: "long" })}.</p>
        : days === "error" || (Array.isArray(days) && !days.length) ? <p className="mut">Forecast unavailable right now.</p>
        : !days ? <p className="mut">Loading forecast…</p>
        : (
          <div className="wx">
            {days.map((d) => (
              <div key={d.day}>
                <div className="k">{local(`${d.day}T12:00:00Z`, { weekday: "short" })}</div>
                <b>{Math.round(d.max)}°</b>
                <div>{weatherWord(d.code)}</div>
                <div className="mut">Rain {d.rain}% · wind {Math.round(d.wind)} km/h</div>
              </div>
            ))}
          </div>
        )}
    </div>
  );
}

function OffSeason({ year, podium }: { year: number; podium: Podium | null }) {
  return (
    <div className="panel weekend">
      <div className="k">Season over</div>
      {podium && (
        <>
          <h2 className="wk-name"><a href={`/${year}/${podium.slug}/`}>{podium.name}</a></h2>
          <ol className="podium">
            {podium.top.map((p) => <li key={p.id}><Flag cc={p.cc} /><a href={`/drivers/${p.id}/`}>{p.name}</a></li>)}
          </ol>
        </>
      )}
      <p className="mut">The {year + 1} calendar isn&apos;t out yet.</p>
    </div>
  );
}
