import Flag from "@/components/Flag";
import TeamBadge, { Stripe } from "@/components/TeamBadge";
import type { HCall, HPrediction, HRow } from "@/lib/history";

const pct = (p: number) => `${Math.round(p * 100)}%`;
const best = (r: HRow): HCall => (r.sat ?? r.fri)!;

/** Friday (after practice) and Saturday (after qualifying) calls for one race, against the result when it's in. */
export default function PredictionTable({ p, names, flags, sprint }: {
  p: HPrediction; names: Record<string, string>; flags: Record<string, string | null>; sprint?: boolean;
}) {
  const nm = (d: string) => names[d] ?? d;
  const done = p.rows.some((r) => r.actual != null);
  const call = p.calls.includes("sat") ? "sat" : "fri";
  const pick = [...p.rows].sort((a, b) => b[call]!.p_win - a[call]!.p_win)[0];
  const winner = p.rows.find((r) => r.actual === 1);
  const top = [...p.rows].sort((a, b) => best(b).p_win - best(a).p_win).slice(0, 6);
  const max = Math.max(...top.flatMap((r) => [r.sat?.p_win ?? 0, r.fri?.p_win ?? 0]));
  const friPick = [...p.rows].sort((a, b) => b.fri!.p_win - a.fri!.p_win)[0];
  return (
    <>
      <h3 className="pred-head">
        {done && winner
          ? <>Called <b>{nm(pick.driver)}</b> → {pick.driver === winner.driver
            ? <span className="up">won ✓</span>
            : <><b>{nm(winner.driver)}</b> won <span className="down">✗</span> <span className="mut">· {nm(pick.driver)} {pick.dnf ? "DNF" : `finished P${pick.actual}`}</span></>}</>
          : <>Forecast · Friday call: <b>{nm(friPick.driver)}</b> {pct(friPick.fri!.p_win)}
            {p.calls.includes("sat") && <> · Saturday call: <b>{nm(pick.driver)}</b> {pct(pick.sat!.p_win)}</>}</>}
      </h3>
      <p className="sub">Win chance after practice (grey) and after qualifying (red), each by a model trained only on
        earlier races.{sprint && " Sprint weekend: the Friday call uses FP1 only."}{" "}
        {p.metrics && <>Saturday call off by {p.metrics.sat.mae} places on average (grid order: {p.metrics.grid.mae}). </>}
        <a href="/predictor/">Every call it has made →</a></p>
      <div className="bars">{top.map((r) => (
        <div key={r.driver} style={{ display: "contents" }}>
          <span>{nm(r.driver)}{r.actual === 1 && " 🏆"}</span>
          <div>
            {r.sat && <div className="bar" style={{ width: `${(100 * r.sat.p_win) / max}%` }} />}
            {r.fri && <div className="bar" style={{ width: `${(100 * r.fri.p_win) / max}%`, background: "var(--gravel)", marginTop: 2 }} />}
          </div>
          <span className="mut">{pct(best(r).p_win)}</span>
        </div>
      ))}</div>
      <div className="scroll-x"><table className="rounds">
        <thead><tr><th aria-hidden /><th className="n">Pred</th><th>Driver</th><th className="hide-sm">Team</th>
          <th className="n">Grid</th><th className="n">Win</th><th className="n">Podium</th><th className="n">Points</th>
          <th className="hide-sm">Why</th><th className="n">Actual</th></tr></thead>
        <tbody>{p.rows.map((r) => {
          const c = best(r);
          const off = r.actual == null || r.dnf ? null : r.actual - c.pos;
          return (
            <tr key={r.driver}>
              <Stripe id={r.team} />
              <td className="n"><b>{c.pos}</b></td>
              <td><Flag cc={flags[r.driver]} /><a href={`/drivers/${r.driver}/`}>{nm(r.driver)}</a></td>
              <td className="hide-sm"><TeamBadge id={r.team} name={names[r.team]} /> <span className="mut">{nm(r.team)}</span></td>
              <td className="n mut">{r.grid ?? "–"}</td>
              <td className="n">{pct(c.p_win)}</td>
              <td className="n">{pct(c.p_podium)}</td>
              <td className="n">{pct(c.p_points)}</td>
              <td className="hide-sm mut">{c.why.join(", ")}</td>
              <td className="n">{r.dnf ? "DNF" : r.actual ?? "–"}{off != null && off !== 0 &&
                <span className={off < 0 ? "up" : "down"}> {off < 0 ? "▲" : "▼"}{Math.abs(off)}</span>}</td>
            </tr>
          );
        })}</tbody>
      </table></div>
    </>
  );
}
