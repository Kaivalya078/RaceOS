"use client";
import { useState, useSyncExternalStore } from "react";
import type { HPrediction, HRace, HWhatIf } from "@/lib/history";
import PredictionTable from "@/components/PredictionTable";
import WhatIfTab from "@/components/WhatIfTab";
import Flag from "@/components/Flag";
import TeamBadge, { Stripe } from "@/components/TeamBadge";

type Tab = { id: string; label: string };
const PRACTICE_LABEL: Record<string, string> = { fp1: "Practice 1", fp2: "Practice 2", fp3: "Practice 3", fp4: "Practice 4" };

const onHash = (cb: () => void) => { addEventListener("hashchange", cb); return () => removeEventListener("hashchange", cb); };

/** Results · Sprint · Qualifying · Grid · Pit stops · Practice, each shown only when F1DB has rows for it.
 *  The open tab is mirrored in the URL hash (#qualifying) so a link can open it. */
export default function RaceTabs({ race, names, flags, prediction, whatIf }: {
  race: HRace; names: Record<string, string>; flags: Record<string, string | null>; prediction?: HPrediction | null;
  whatIf?: HWhatIf | null;
}) {
  const tabs: Tab[] = [
    race.results.length ? { id: "results", label: "Results" } : null,
    race.sprint.length ? { id: "sprint", label: "Sprint" } : null,
    race.qualifying.length ? { id: "qualifying", label: "Qualifying" } : null,
    race.grid.length ? { id: "grid", label: "Grid" } : null,
    race.pit_stops.length ? { id: "pit-stops", label: "Pit stops" } : null,
    ...Object.keys(race.practice).sort().map((k) => ({ id: k, label: PRACTICE_LABEL[k] ?? k })),
    prediction ? { id: "prediction", label: "Prediction" } : null,
    whatIf ? { id: "what-if", label: "What-if" } : null,
  ].filter((t): t is Tab => t !== null);
  const hash = useSyncExternalStore(onHash, () => location.hash.slice(1), () => "");
  const [picked, setPicked] = useState<string | null>(null);
  const open = picked ?? (tabs.some((t) => t.id === hash) ? hash : tabs[0]?.id);
  if (!tabs.length) return null;

  const pick = (id: string) => { setPicked(id); history.replaceState(null, "", `#${id}`); };
  const who = (id: string) => <><Flag cc={flags[id]} /><a href={`/drivers/${id}/`}>{names[id] ?? id}</a></>;
  const team = (id: string | null) => id
    ? <><TeamBadge id={id} name={names[id]} /> <a className="mut" href={`/constructors/${id}/`}>{names[id] ?? id}</a></> : null;

  return (
    <section>
      <div className="tabs" role="tablist">
        {tabs.map((t) => (
          <button key={t.id} role="tab" aria-selected={open === t.id} className={open === t.id ? "on kerb-tab" : ""} onClick={() => pick(t.id)}>
            {t.label}
          </button>
        ))}
      </div>
      <div className="scroll-x">
        {(open === "results" || open === "sprint") && (
          <table className="rounds">
            <thead><tr><th aria-hidden /><th className="n">Pos</th><th>Driver</th><th className="hide-sm">Constructor</th><th className="n">Grid</th><th className="n">Laps</th><th>Time / reason</th><th className="n">Pts</th></tr></thead>
            <tbody>{(open === "results" ? race.results : race.sprint).map((r, i) => (
              <tr key={`${r.driver}-${i}`}>
                <Stripe id={r.constructor} />
                <td className="n">{r.pos ?? <span className="mut">{r.pos_text}</span>}</td>
                <td>{who(r.driver)}{r.fl && <span className="tag" title="Fastest lap">FL</span>}</td>
                <td className="hide-sm">{team(r.constructor)}</td>
                <td className="n mut">{r.grid ?? ""}</td>
                <td className="n mut">{r.laps ?? ""}</td>
                <td className={r.pos === 1 ? "" : "mut"}>{r.pos === 1 ? r.time : r.gap ?? r.reason ?? ""}</td>
                <td className="n">{r.pts ? r.pts : ""}</td>
              </tr>
            ))}</tbody>
          </table>
        )}
        {open === "prediction" && prediction && <PredictionTable p={prediction} names={names} flags={flags} sprint={race.sprint.length > 0} />}
        {open === "what-if" && whatIf && <WhatIfTab data={whatIf} names={names} />}
        {open === "qualifying" && (
          <table className="rounds">
            <thead><tr><th aria-hidden /><th className="n">Pos</th><th>Driver</th><th className="hide-sm">Constructor</th>
              {race.qualifying.some((q) => q.q1) ? <><th className="n">Q1</th><th className="n">Q2</th><th className="n">Q3</th></> : <th className="n">Time</th>}
              <th className="n">Gap</th></tr></thead>
            <tbody>{race.qualifying.map((q, i) => (
              <tr key={`${q.driver}-${i}`}>
                <Stripe id={q.constructor} />
                <td className="n">{q.pos ?? <span className="mut">{q.pos_text}</span>}</td>
                <td>{who(q.driver)}</td>
                <td className="hide-sm">{team(q.constructor)}</td>
                {race.qualifying.some((x) => x.q1)
                  ? <><td className="n">{q.q1 ?? ""}</td><td className="n">{q.q2 ?? ""}</td><td className="n">{q.q3 ?? ""}</td></>
                  : <td className="n">{q.time ?? ""}</td>}
                <td className="n mut">{q.gap ?? ""}</td>
              </tr>
            ))}</tbody>
          </table>
        )}
        {open === "grid" && (
          <table className="rounds">
            <thead><tr><th aria-hidden /><th className="n">Pos</th><th>Driver</th><th className="hide-sm">Constructor</th><th>Penalty</th></tr></thead>
            <tbody>{race.grid.map((g, i) => (
              <tr key={`${g.driver}-${i}`}>
                <Stripe id={g.constructor} />
                <td className="n">{g.pos ?? <span className="mut">{g.pos_text}</span>}</td>
                <td>{who(g.driver)}</td><td className="hide-sm">{team(g.constructor)}</td><td className="mut">{g.penalty ?? ""}</td>
              </tr>
            ))}</tbody>
          </table>
        )}
        {open === "pit-stops" && (
          <table className="rounds">
            <thead><tr><th aria-hidden /><th className="n">Lap</th><th>Driver</th><th className="hide-sm">Constructor</th><th className="n">Stop</th><th className="n">Time</th></tr></thead>
            <tbody>{[...race.pit_stops].sort((a, b) => (a.lap ?? 0) - (b.lap ?? 0)).map((p, i) => (
              <tr key={i}>
                <Stripe id={p.constructor} />
                <td className="n">{p.lap ?? ""}</td><td>{who(p.driver)}</td><td className="hide-sm">{team(p.constructor)}</td>
                <td className="n mut">{p.stop ?? ""}</td><td className="n">{p.time ?? ""}</td>
              </tr>
            ))}</tbody>
          </table>
        )}
        {open?.startsWith("fp") && (
          <table className="rounds">
            <thead><tr><th aria-hidden /><th className="n">Pos</th><th>Driver</th><th className="hide-sm">Constructor</th><th className="n">Time</th><th className="n">Gap</th><th className="n">Laps</th></tr></thead>
            <tbody>{(race.practice[open] ?? []).map((p, i) => (
              <tr key={`${p.driver}-${i}`}>
                <Stripe id={p.constructor} />
                <td className="n">{p.pos ?? <span className="mut">{p.pos_text}</span>}</td>
                <td>{who(p.driver)}</td><td className="hide-sm">{team(p.constructor)}</td>
                <td className="n">{p.time ?? ""}</td><td className="n mut">{p.gap ?? ""}</td><td className="n mut">{p.laps ?? ""}</td>
              </tr>
            ))}</tbody>
          </table>
        )}
      </div>
    </section>
  );
}
