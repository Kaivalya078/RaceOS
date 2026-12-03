"use client";
import { useState } from "react";
import { clashes, scenario, type Entry } from "@/lib/hopium";
import { teamStyle } from "@/lib/teams";

export type Battle = {
  label: string;
  entries: (Entry & { name: string; team: string | null })[];
  cars: { key: string; entry: string; name: string; team: string | null }[];
};
export type Left = { name: string; sprint: boolean }[];

const OPTIONS = [...Array.from({ length: 20 }, (_, i) => i + 1), 0];

/** Pick finishing positions for the cars in a fight over the remaining races; see who ends ahead. */
export default function HopiumScenario({ battles, rounds }: { battles: Battle[]; rounds: Left }) {
  const [which, setWhich] = useState(0);
  const [picks, setPicks] = useState<Record<string, number>>({});
  const b = battles[which];
  if (!b) return null;
  const sessions = rounds.flatMap((r) => [...(r.sprint ? [{ round: r.name, sprint: true }] : []), { round: r.name, sprint: false }]);
  const k = (car: string, i: number) => `${which}|${car}|${i}`;
  const race: Record<string, (number | null)[]> = {}, sprint: Record<string, (number | null)[]> = {};
  for (const car of b.cars) sessions.forEach((s, i) => {
    const p = picks[k(car.key, i)] ?? 0;
    ((s.sprint ? sprint : race)[car.entry] ??= []).push(p || null);
  });
  const out = scenario(b.entries, race, sprint);
  // Positions given to two cars in one session can't happen: mark them and hold the verdict.
  const bad = sessions.map((_, i) => clashes(b.cars.map((car) => picks[k(car.key, i)] || null)));
  const name = (id: string) => b.entries.find((e) => e.id === id)!.name;
  const clash = bad.findIndex((c) => c.length);
  const verdict = clash >= 0
    ? `Two cars can't both finish P${bad[clash][0]} in ${sessions[clash].round.replace(" Grand Prix", "")}${sessions[clash].sprint ? " sprint" : ""}`
    : out[0].pts === out[1].pts
    ? `Level on ${out[0].pts}: countback decides`
    : `${name(out[0].id)} ahead · ${out.map((e) => e.pts).join(" to ")}`;

  return (
    <div className="panel">
      <div className="k">Build the result</div>
      {battles.length > 1 && (
        <select className="pick" value={which} onChange={(e) => setWhich(Number(e.target.value))} aria-label="Which fight">
          {battles.map((x, i) => <option key={x.label} value={i}>{x.label}</option>)}
        </select>
      )}
      <div className="scroll-x"><table className="rounds scen">
        <thead><tr><th aria-hidden /><th>Car</th>{sessions.map((s, i) => <th key={i}>{s.round.replace(" Grand Prix", "")}{s.sprint ? " sprint" : ""}</th>)}</tr></thead>
        <tbody>
          {b.cars.map((car) => (
            <tr key={car.key}>
              <td className="stripe" style={{ background: teamStyle(car.team).color }} aria-hidden />
              <td>{car.name}</td>
              {sessions.map((_, i) => (
                <td key={i}>
                  <select className={bad[i].includes(picks[k(car.key, i)] ?? 0) ? "pick clash" : "pick"} value={picks[k(car.key, i)] ?? 0} aria-label={`${car.name} finish`}
                    onChange={(e) => setPicks({ ...picks, [k(car.key, i)]: Number(e.target.value) })}>
                    {OPTIONS.map((p) => <option key={p} value={p}>{p ? `P${p}` : "DNF / no score"}</option>)}
                  </select>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table></div>
      <div className={clash >= 0 ? "verdict clash" : "verdict"} aria-live="polite">{verdict}</div>
    </div>
  );
}
