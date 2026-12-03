"use client";
import { useEffect, useMemo, useState } from "react";
import Flag from "@/components/Flag";
import TeamBadge from "@/components/TeamBadge";
import { aggregate, PCT_MIN_STARTS, type Line, type Metric } from "@/lib/stats";

type Data = { d: Line[]; c: Line[]; names: Record<string, [string, string | null]> };
const COLS: [Metric, string][] = [["starts", "Starts"], ["wins", "Wins"], ["podiums", "Podiums"], ["poles", "Poles"],
  ["fl", "Fastest laps"], ["pts", "Champ. points"], ["titles", "Titles"], ["pct", "Win %"]];

/** All-time or era rankings, re-ranked in the browser from per-season lines. */
export default function Leaderboard() {
  const [data, setData] = useState<Data | null>(null);
  const [err, setErr] = useState(false);
  const [teams, setTeams] = useState(false);
  const [metric, setMetric] = useState<Metric>("wins");
  const [range, setRange] = useState<[number, number] | null>(null);
  useEffect(() => {
    fetch("/data/history/leaders.json").then((r) => (r.ok ? r.json() : Promise.reject())).then(setData).catch(() => setErr(true));
  }, []);
  const years = useMemo(() => (data ? [...new Set(data.d.map((l) => l[0]))].sort((a, b) => a - b) : []), [data]);
  if (err) return <p className="mut">The leaderboard data could not be loaded.</p>;
  if (!data) return <p className="mut">Loading…</p>;
  const [from, to] = range ?? [years[0], years.at(-1)!];
  const rows = aggregate(teams ? data.c : data.d, from, to, metric).slice(0, 50);
  const decades = [...new Set(years.map((y) => Math.floor(y / 10) * 10))];
  const yearSel = (v: number, set: (n: number) => void, label: string) => (
    <select aria-label={label} value={v} onChange={(e) => set(Number(e.target.value))}>
      {years.map((y) => <option key={y} value={y}>{y}</option>)}
    </select>
  );

  return (
    <section>
      <div className="pickers">
        <button aria-pressed={!teams} onClick={() => setTeams(false)}>Drivers</button>
        <button aria-pressed={teams} onClick={() => setTeams(true)}>Teams</button>
      </div>
      <div className="pickers">
        <button aria-pressed={!range} onClick={() => setRange(null)}>All time</button>
        {decades.map((d) => (
          <button key={d} aria-pressed={from === Math.max(d, years[0]) && to === Math.min(d + 9, years.at(-1)!) && !!range}
            onClick={() => setRange([Math.max(d, years[0]), Math.min(d + 9, years.at(-1)!)])}>{d}s</button>
        ))}
        <label>From {yearSel(from, (n) => setRange([n, Math.max(n, to)]), "From year")}</label>
        <label>to {yearSel(to, (n) => setRange([Math.min(from, n), n]), "To year")}</label>
      </div>
      {!rows.length ? <p className="mut">Nobody qualifies{metric === "pct" ? ` (win % needs at least ${PCT_MIN_STARTS} starts in these years)` : ""}.</p> : (
        <div className="scroll-x"><table className="rounds lead">
          <thead><tr><th className="n">#</th><th>{teams ? "Team" : "Driver"}</th>
            {COLS.filter(([m]) => !(teams && m === "fl")).map(([m, label]) => (
              <th key={m} className="n" aria-sort={metric === m ? "descending" : undefined}>
                <button className={metric === m ? "on" : ""} onClick={() => setMetric(m)}>{label}</button>
              </th>
            ))}</tr></thead>
          <tbody>{rows.map((r, i) => {
            const [name, cc] = data.names[r.id] ?? [r.id, null];
            return (
              <tr key={r.id}>
                <td className="n mut">{i + 1}</td>
                <td>{teams ? <><TeamBadge id={r.id} name={name} /> <a href={`/constructors/${r.id}/`}>{name}</a></>
                  : <><Flag cc={cc} /><a href={`/drivers/${r.id}/`}>{name}</a></>}</td>
                {COLS.filter(([m]) => !(teams && m === "fl")).map(([m]) => (
                  <td key={m} className={`n${metric === m ? " on" : ""}`}>
                    {m === "pct" ? (r.starts >= PCT_MIN_STARTS ? `${r.pct.toFixed(1)}` : "") : r[m] || ""}
                  </td>
                ))}
              </tr>
            );
          })}</tbody>
        </table></div>
      )}
      <p className="sub">Top 50. Grands Prix only (no sprints); points are championship points (dropped scores removed, sprint points included).</p>
    </section>
  );
}
