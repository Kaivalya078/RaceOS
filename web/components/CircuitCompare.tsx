"use client";
import { useEffect, useState } from "react";
import type { Person } from "@/components/DriverPick";
import Flag from "@/components/Flag";
import TeamBadge from "@/components/TeamBadge";
import { usePair } from "@/components/usePair";

type Card = { id: string; name: string; place: string; cc: string | null; length: number | null; turns: number | null;
  type: string; direction: string; races: number; first: number | null; last: number | null;
  winners: [string, number][]; teams: [string, number][]; pole_win: number | null };
const DEFAULTS: [string, string] = ["monza", "monaco"];
const word = (s: string) => s.charAt(0) + s.slice(1).toLowerCase().replaceAll("_", " ");

/** Two circuits side by side. */
export default function CircuitCompare({ teamNames }: { teamNames: Record<string, string> }) {
  const [data, setData] = useState<{ cards: Card[]; people: Person[] } | null>(null);
  const [err, setErr] = useState(false);
  useEffect(() => {
    const get = (p: string) => fetch(p).then((r) => (r.ok ? r.json() : Promise.reject()));
    Promise.all([get("/data/history/circuit-cards.json"), get("/data/history/people.json")])
      .then(([cards, people]) => setData({ cards, people })).catch(() => setErr(true));
  }, []);
  const [pair, setPair] = usePair((id) => !!data?.cards.some((c) => c.id === id), DEFAULTS);
  if (err) return <p className="mut">The data could not be loaded.</p>;
  if (!data || !pair) return <p className="mut">Loading…</p>;
  const cards = pair.map((id) => data.cards.find((c) => c.id === id)!);
  const driver = (id: string) => data.people.find((p) => p[0] === id) ?? [id, id, null];
  const sel = (k: 0 | 1) => (
    <select aria-label={k ? "Second circuit" : "First circuit"} value={pair[k]}
      onChange={(e) => e.target.value !== pair[1 - k] && setPair(k ? [pair[0], e.target.value] : [e.target.value, pair[1]])}>
      {data.cards.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
    </select>
  );
  const row = (label: string, f: (c: Card) => React.ReactNode) => (
    <tr key={label}><th scope="row" className="mut">{label}</th>{cards.map((c) => <td key={c.id}>{f(c)}</td>)}</tr>
  );

  return (
    <>
      <div className="filters">{sel(0)}<span className="mut">vs</span>{sel(1)}</div>
      <div className="scroll-x"><table className="rounds cmp">
        <thead><tr><th aria-hidden />{cards.map((c) => <th key={c.id}><Flag cc={c.cc} /><a href={`/circuits/${c.id}/`}>{c.name}</a></th>)}</tr></thead>
        <tbody>
          {row("Place", (c) => c.place)}
          {row("Length", (c) => (c.length ? `${c.length.toFixed(3)} km` : "–"))}
          {row("Corners", (c) => c.turns ?? "–")}
          {row("Type", (c) => `${word(c.type)}, ${word(c.direction)}`)}
          {row("Grands Prix", (c) => (c.races ? `${c.races} (${c.first === c.last ? c.first : `${c.first}–${c.last}`})` : "None yet"))}
          {row("Pole-sitter won", (c) => (c.pole_win == null ? "–" : `${c.pole_win}%`))}
          {row("Most wins", (c) => (c.winners.length ? <ul className="plain tight">{c.winners.map(([id, n]) => {
            const [, name, cc] = driver(id);
            return <li key={id}><Flag cc={cc} /><a href={`/drivers/${id}/`}>{name}</a> <span className="mut">{n}</span></li>;
          })}</ul> : "–"))}
          {row("Most team wins", (c) => (c.teams.length ? <ul className="plain tight">{c.teams.map(([id, n]) => (
            <li key={id}><TeamBadge id={id} name={teamNames[id]} /> <a href={`/constructors/${id}/`}>{teamNames[id] ?? id}</a> <span className="mut">{n}</span></li>
          ))}</ul> : "–"))}
        </tbody>
      </table></div>
    </>
  );
}
