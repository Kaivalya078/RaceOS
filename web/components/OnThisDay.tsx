"use client";
import { useEffect, useState, useSyncExternalStore } from "react";
import Flag from "@/components/Flag";
import { dayKey } from "@/lib/stats";

type Ev = [string, number, "race" | "born" | "win1" | "title", ...string[]];
type Data = { e: Ev[]; names: Record<string, [string, string | null]> };
const noop = () => () => {};
const todayKey = () => dayKey(new Date());

/** Races, birthdays, first wins and title deciders on one calendar day; opens on the visitor's today. */
export default function OnThisDay() {
  const today = useSyncExternalStore(noop, todayKey, () => null);
  const [picked, setPicked] = useState<string | null>(null);
  const [data, setData] = useState<Data | null>(null);
  const [err, setErr] = useState(false);
  useEffect(() => {
    fetch("/data/history/onthisday.json").then((r) => (r.ok ? r.json() : Promise.reject())).then(setData).catch(() => setErr(true));
  }, []);
  const day = picked ?? today;
  if (err) return <p className="mut">The data could not be loaded.</p>;
  if (!data || !day) return <p className="mut">Loading…</p>;
  const who = (id: string) => {
    const [name, cc] = data.names[id] ?? [id, null];
    return <><Flag cc={cc} /><a href={`/drivers/${id}/`}>{name}</a></>;
  };
  const of = (k: Ev[2]) => data.e.filter((e) => e[0] === day && e[2] === k);
  const races = of("race"), born = of("born"), firsts = of("win1"), titles = of("title");
  const label = new Date(`2024-${day}T12:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "long", timeZone: "UTC" });

  return (
    <>
      <div className="filters">
        <label className="mut">Date <input type="date" aria-label="Pick a day" value={`2024-${day}`}
          onChange={(e) => e.target.value && setPicked(e.target.value.slice(5, 10))} /></label>
        {picked && picked !== today && <button className="pick" onClick={() => setPicked(null)}>Back to today</button>}
      </div>
      <h2>{label}</h2>
      {!races.length && !born.length && !firsts.length && !titles.length && <p className="mut">Nothing happened in Formula 1 on this day.</p>}
      {titles.length > 0 && <section><h3>Championships decided</h3><ul className="plain">
        {titles.map(([, y, , id, slug, name]) => <li key={`t${y}`}><b>{y}</b> {who(id)} clinched the title at the <a href={`/${y}/${slug}/`}>{name}</a></li>)}
      </ul></section>}
      {races.length > 0 && <section><h3>Races</h3><ul className="plain">
        {races.map(([, y, , name, slug, winner]) => <li key={`r${y}${slug}`}><b>{y}</b> <a href={`/${y}/${slug}/`}>{name}</a>{winner && <> · won by {who(winner)}</>}</li>)}
      </ul></section>}
      {firsts.length > 0 && <section><h3>First wins</h3><ul className="plain">
        {firsts.map(([, y, , id, slug, name]) => <li key={`f${id}`}><b>{y}</b> {who(id)} won for the first time, at the <a href={`/${y}/${slug}/`}>{name}</a></li>)}
      </ul></section>}
      {born.length > 0 && <section><h3>Born on this day</h3><ul className="plain">
        {born.map(([, y, , id]) => <li key={`b${id}`}><b>{y}</b> {who(id)}</li>)}
      </ul></section>}
    </>
  );
}
