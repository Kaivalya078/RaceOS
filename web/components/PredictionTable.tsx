import Flag from "@/components/Flag";
import TeamBadge, { Stripe } from "@/components/TeamBadge";
import type { HPrediction } from "@/lib/history";

const pct = (p: number) => `${Math.round(p * 100)}%`;

/** Predicted vs actual finishing order for one race (made after qualifying, before the race). */
export default function PredictionTable({ p, names, flags }: {
  p: HPrediction; names: Record<string, string>; flags: Record<string, string | null>;
}) {
  const m = p.metrics;
  return (
    <>
      <p className="sub">Made after qualifying, by a model trained only on races before this one.{" "}
        {m && <>Winner {m.model.winner ? "right" : "wrong"} · podium {m.model.podium} of 3 · off by {m.model.mae} places on
          average (grid order: {m.grid.mae}). </>}<a href="/predictor/">How the predictor works →</a></p>
      <table className="rounds">
        <thead><tr><th aria-hidden /><th className="n">Predicted</th><th>Driver</th><th className="hide-sm">Team</th>
          <th className="n">Grid</th><th className="n">Podium</th><th className="n">Points</th><th className="n">Actual</th></tr></thead>
        <tbody>{p.rows.map((r) => {
          const off = r.actual == null ? null : r.actual - r.pred;
          return (
            <tr key={r.driver}>
              <Stripe id={r.team} />
              <td className="n"><b>{r.pred}</b></td>
              <td><Flag cc={flags[r.driver]} /><a href={`/drivers/${r.driver}/`}>{names[r.driver] ?? r.driver}</a></td>
              <td className="hide-sm"><TeamBadge id={r.team} name={names[r.team]} /> <span className="mut">{names[r.team] ?? r.team}</span></td>
              <td className="n mut">{r.grid}</td>
              <td className="n">{pct(r.p_podium)}</td>
              <td className="n">{pct(r.p_points)}</td>
              <td className="n">{r.actual ?? "–"}{off != null && off !== 0 &&
                <span className={off < 0 ? "up" : "down"}> {off < 0 ? "▲" : "▼"}{Math.abs(off)}</span>}</td>
            </tr>
          );
        })}</tbody>
      </table>
    </>
  );
}
