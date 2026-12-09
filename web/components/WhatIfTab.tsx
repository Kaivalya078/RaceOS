"use client";
import { useState } from "react";
import type { HWhatIf } from "@/lib/history";
import { compare, planName, stopsText } from "@/lib/whatif";

// One place for the tyre colours
const COLOUR: Record<string, string> = { SOFT: "var(--kerb)", MEDIUM: "#e8c547", HARD: "var(--paint)" };

const Chips = ({ compounds }: { compounds: string[] }) => (
  <>{compounds.map((c, i) => (
    <span key={i} title={c.toLowerCase()} style={{ display: "inline-block", width: 10, height: 10, borderRadius: "50%",
      background: COLOUR[c] ?? "var(--gravel)", marginRight: 4 }} />
  ))}</>
);

/** Where the simulator says one driver would have finished on other tyre plans, everyone else as they really ran. */
export default function WhatIfTab({ data, names }: { data: HWhatIf; names: Record<string, string> }) {
  const drivers = [...data.drivers].sort((a, b) => (a.actual ?? 99) - (b.actual ?? 99) || a.grid - b.grid);
  const [pick, setPick] = useState(drivers.find((d) => d.actual === 1)?.driver ?? drivers[0]?.driver);
  const d = drivers.find((x) => x.driver === pick) ?? drivers[0];
  if (!d) return <p className="sub">No drivers to show for this race.</p>;
  const nm = (id: string) => names[id] ?? id;
  const real = d.plans.find((p) => p.real);
  const sc = data.sc_laps.length ? ` Safety cars on lap${data.sc_laps.length > 1 ? "s" : ""} ${data.sc_laps.join(", ")} happen as they did.` : "";
  return (
    <>
      <p className="sub">Replays this race with every car on its real tyre plan and real pace, then moves one driver onto
        other plans.{sc} It is a model, not a certainty: gaps under half a place count as “about the same”.</p>
      <div className="pickers">
        <label htmlFor="whatif-driver">Driver</label>
        <select id="whatif-driver" className="pick" value={d.driver} onChange={(e) => setPick(e.target.value)}>
          {drivers.map((x) => <option key={x.driver} value={x.driver}>{nm(x.driver)}</option>)}
        </select>
      </div>
      <h3 className="pred-head"><b>{nm(d.driver)}</b> started P{d.grid}{d.actual != null && <>, finished P{d.actual}</>}
        {d.retired_lap != null && <>, retired on lap {d.retired_lap}</>}
        {d.sim_place != null && d.retired_lap == null && <span className="mut"> · the replay has them at P{d.sim_place.toFixed(1)} on the plan they ran</span>}</h3>
      {real ? (
        <div className="scroll-x"><table className="rounds">
          <thead><tr><th>Plan</th><th className="n" title="Expected finish: the average over 100 simulated races">Finish</th><th className="n hide-sm">Points</th><th>vs real plan</th></tr></thead>
          <tbody>{d.plans.map((p) => {
            const c = compare(p.place, real.place);
            return (
              <tr key={`${p.compounds.join("")}-${p.stops.join(",")}`}>
                <td className="wrap"><Chips compounds={p.compounds} />{planName(p.compounds)}{p.real && <span className="tag">ran this</span>}
                  <div className="mut">{stopsText(p.stops)}</div></td>
                <td className="n">P{p.place.toFixed(1)}</td>
                <td className="n hide-sm">{p.points.toFixed(1)}</td>
                <td className={`wrap ${c.tone === "flat" ? "mut" : c.tone}`}>{p.real ? "" : c.text}</td>
              </tr>
            );
          })}</tbody>
        </table></div>
      ) : <p className="sub">Retired on lap {d.retired_lap}, so there is nothing to compare.</p>}
      <p className="sub">{data.replay.sim != null
        ? <>On this race the replay was off by {data.replay.sim.toFixed(2)} places per finisher on average. </> : null}
        <a href="/strategy/">How far to trust it →</a></p>
    </>
  );
}
