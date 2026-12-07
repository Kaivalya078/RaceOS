"use client";
import { useEffect, useState, useSyncExternalStore } from "react";
import Flag from "@/components/Flag";
import { dayLabel, forecastUrl, forecastWindow, nextSession, parseForecast, seasonState, SESSION_LABEL, weatherWord, type Day, type Sess }
  from "@/lib/live";

export type WRound = { round: number; name: string; slug: string; cc: string | null; circuit: string; lat: number; lng: number;
  date: string; sessions: Sess[] };
/** Next season's opener, hand-entered from F1's calendar until the data feeds carry it (session times come later). */
export type Opener = { year: number; name: string; cc: string; circuit: string; start: string; end: string };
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

function Countdown({ left }: { left: number | null }) {
  return (
    <div className="cd" aria-live="off">
      {[[86_400_000, "days"], [3_600_000, "hrs"], [60_000, "min"], [1000, "sec"]].map(([ms, w], i, a) => (
        <span key={w}><b>{left == null ? "--" : pad(Math.floor((left % (i ? (a[i - 1][0] as number) : Infinity)) / (ms as number)))}</b>
          <small>{w}</small></span>
      ))}
    </div>
  );
}
const local = (iso: string, o: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat(undefined, o).format(new Date(iso));
const utc = (iso: string, o: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat("en-GB", { ...o, timeZone: "UTC" }).format(new Date(iso));

/** Next race weekend: countdown, every session in the visitor's timezone, weather. Off-season: last podium. */
export default function Weekend({ year, rounds, podium, opener }:
  { year: number; rounds: WRound[]; podium: Podium | null; opener?: Opener | null }) {
  const t = useNow();
  const next = t == null ? null : nextSession(rounds, new Date(t));
  if (t != null && !next) {
    return seasonState(rounds, new Date(t)) === "awaiting-results"
      ? <OffSeason year={year} podium={null} pending /> : <OffSeason year={year} podium={podium} opener={opener} t={t} />;
  }
  const r = next ? rounds.find((x) => x.round === next.round)! : rounds[0];
  if (!r) return <OffSeason year={year} podium={podium} />;
  const cur = next ? r.sessions[next.index] : null;
  const tr = next?.target ? rounds.find((x) => x.round === next.target!.round) : null;
  const target = tr && next?.target ? tr.sessions[next.target.index] : null;
  const left = target && t != null ? Math.max(0, Date.parse(target.start) - t) : null;
  const fmt = t == null ? utc : local;
  const zone = t == null ? "UTC" : local(r.sessions[0]?.start ?? r.date, { timeZoneName: "short" }).split(" ").pop();

  return (
    <>
      <div className="panel weekend">
        <div className="k"><Flag cc={r.cc} />Round {r.round} · {r.circuit}</div>
        <h2 className="wk-name"><a href={`/${year}/${r.slug}/`}>{r.name}</a></h2>
        {next?.live && <div className="cd-live">{SESSION_LABEL[cur!.kind]} is on now</div>}
        {(!next?.live || target) && <Countdown left={left} />}
        {target && <div className="k">until {SESSION_LABEL[target.kind]}{tr !== r ? ` · ${tr!.name}` : ""}</div>}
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
  const [days, setDays] = useState<Day[] | { error: string } | null>(null);
  const dates = [...new Set(r.sessions.map((s) => s.start.slice(0, 10)))];
  const win = forecastWindow(r.date, new Date());
  useEffect(() => {
    if (!win.ok || !dates.length) return;
    const url = forecastUrl(r.lat, r.lng);
    fetch(url, { signal: AbortSignal.timeout(8000) })
      .then(async (x) => (x.ok ? x.json() : Promise.reject(new Error(`HTTP ${x.status}${x.headers.get("content-type")?.includes("json") ? `: ${(await x.text()).slice(0, 120)}` : ""}`))))
      .then((j) => { const d = parseForecast(j, dates); setDays(d.length ? d : { error: "no data for the race days" }); })
      .catch((e: Error) => { console.warn("Open-Meteo", e); setDays({ error: e.name === "TimeoutError" ? "timed out" : e.message }); });
  }, [r.lat, r.lng, win.ok, dates.join()]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="panel">
      <div className="k">Weather at {r.circuit}</div>
      {!win.ok ? <p className="mut">The forecast opens on {dayLabel(win.from, { day: "numeric", month: "long" })}.</p>
        : days && "error" in days ? <p className="mut">Forecast unavailable right now ({days.error}).</p>
        : !days ? <p className="mut">Loading forecast…</p>
        : (
          <div className="wx">
            {days.map((d) => (
              <div key={d.day}>
                <div className="k">{dayLabel(d.day, { weekday: "short" })}</div>
                <b>{Math.round(d.max)}°</b>
                <div>{weatherWord(d.code)}</div>
                <div className="mut">Rain {d.rain == null ? "–" : `${d.rain}%`} · wind {Math.round(d.wind)} km/h</div>
              </div>
            ))}
          </div>
        )}
    </div>
  );
}

function OffSeason({ year, podium, pending, opener, t }:
  { year: number; podium: Podium | null; pending?: boolean; opener?: Opener | null; t?: number }) {
  if (pending) return (
    <div className="panel weekend">
      <div className="k">Season finale finished</div>
      <p className="mut">Results and final standings appear after the next data update.</p>
    </div>
  );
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
      {opener && opener.year > year ? (
        <div className="opener">
          <div className="k"><Flag cc={opener.cc} />{opener.year} season opener · {opener.circuit}</div>
          <h3 className="wk-name">{opener.name}</h3>
          <Countdown left={t == null ? null : Math.max(0, Date.parse(opener.start + "T00:00:00Z") - t)} />
          <div className="k">until the weekend starts · {utc(opener.start + "T00:00:00Z", { day: "numeric", month: "short" })}
            –{utc(opener.end + "T00:00:00Z", { day: "numeric", month: "short", year: "numeric" })} · session times not out yet</div>
        </div>
      ) : <p className="mut">The {year + 1} calendar isn&apos;t out yet.</p>}
    </div>
  );
}
