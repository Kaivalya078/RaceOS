"use client";
import { useEffect, useState } from "react";
import DriverPick, { type Person } from "@/components/DriverPick";
import Flag from "@/components/Flag";
import TeamBadge from "@/components/TeamBadge";
import { usePair } from "@/components/usePair";
import { shortestPath, type Graph } from "@/lib/h2h";

const DEFAULTS: [string, string] = ["juan-manuel-fangio", "max-verstappen"];

/** The shortest chain of teammates linking any two drivers. */
export default function TeammatePath({ teamNames }: { teamNames: Record<string, string> }) {
  const [data, setData] = useState<{ g: Graph; people: Person[] } | null>(null);
  const [err, setErr] = useState(false);
  useEffect(() => {
    const get = (p: string) => fetch(p).then((r) => (r.ok ? r.json() : Promise.reject()));
    Promise.all([get("/data/history/teammates.json"), get("/data/history/people.json")])
      .then(([g, people]) => setData({ g, people })).catch(() => setErr(true));
  }, []);
  const [pair, setPair] = usePair((id) => !!data?.people.some((p) => p[0] === id), DEFAULTS);
  if (err) return <p className="mut">The data could not be loaded.</p>;
  if (!data || !pair) return <p className="mut">Loading…</p>;
  const [a, b] = pair;
  const who = (id: string) => data.people.find((p) => p[0] === id) ?? [id, id, null];
  const path = shortestPath(data.g, a, b);

  return (
    <>
      <div className="filters h2h-pick">
        <DriverPick people={data.people} value={a} onPick={(id) => id !== b && setPair([id, b])} label="From driver" />
        <span className="mut">to</span>
        <DriverPick people={data.people} value={b} onPick={(id) => id !== a && setPair([a, id])} label="To driver" />
      </div>
      {!path ? <p className="mut">No chain of teammates links these two drivers.</p> : (
        <>
          <h2>{path.length - 1} teammate{path.length === 2 ? "" : "s"} apart</h2>
          <ol className="chain">{path.map((l) => {
            const [id, name, cc] = who(l.id);
            return (
              <li key={id}>
                {l.team && <div className="via mut"><TeamBadge id={l.team} name={teamNames[l.team]} /> teammates at {teamNames[l.team] ?? l.team} in {l.year}</div>}
                <div className="who"><Flag cc={cc} /><a href={`/drivers/${id}/`}>{name}</a></div>
              </li>
            );
          })}</ol>
        </>
      )}
    </>
  );
}
