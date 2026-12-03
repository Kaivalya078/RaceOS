import { pageMeta } from "@/lib/data";
import { getPredictor, type Metrics } from "@/lib/history";

export const metadata = pageMeta("Race predictor: how accurate is it? – RaceOS",
  "A post-qualifying Formula 1 race predictor, tested race by race against grid order and qualifying order.");

const LABEL: Record<string, string> = {
  qpos: "Qualifying position", grid: "Grid position", t_form5: "Team form (last 5 races)", d_form5: "Driver form (last 5 races)",
  gap_pct: "Gap to pole in qualifying", d_circuit: "Driver's record at the circuit", field: "Number of starters",
  d_dnf20: "Driver retirement rate (last 20)", t_dnf20: "Team retirement rate (last 20)",
};
const ROWS: [keyof Metrics, string, (v: number) => string, boolean][] = [
  ["winner", "Winner right", (v) => `${v}%`, true], ["podium", "Podium drivers right (of 3)", (v) => v.toFixed(2), true],
  ["mae", "Average error (places)", (v) => v.toFixed(2), false], ["rho", "Order correlation (1 = perfect)", (v) => v.toFixed(3), true],
];

export default function PredictorPage() {
  const p = getPredictor();
  const s = p.summary, top = p.importance[0][1];
  const best = (k: keyof Metrics, hi: boolean) => {
    const vals = [s.model[k], s.grid[k], s.quali[k]];
    return hi ? Math.max(...vals) : Math.min(...vals);
  };
  return (
    <main className="wrap" data-section="predictor">
      <div className="hero hero-text"><div>
        <div className="crumb">Predictor <b>/ {p.races.length} races tested</b> / {p.years.join("–")}</div>
        <h1>Race predictor</h1>
        <p className="lede">After qualifying, before the lights go out: where each driver will finish, and their chance of a
          podium and of points. Every race below was predicted by a model trained only on races before it
          ({p.trained_from} onwards), so these numbers are what it would really have scored.</p>
      </div></div>
      {p.next && <section className="panel"><b>Next race:</b> <a href={`/${p.next.year}/${p.next.slug}/#prediction`}>{p.next.year} {p.next.name} prediction →</a></section>}
      <section>
        <h2>Against the simple guesses</h2>
        <p className="sub">The grid is hard to beat: most races finish close to it. Bold marks the best of the three.</p>
        <div className="scroll-x"><table className="rounds">
          <thead><tr><th /><th className="n">Model</th><th className="n">Finish = grid</th><th className="n">Finish = qualifying</th></tr></thead>
          <tbody>{ROWS.map(([k, label, f, hi]) => (
            <tr key={k}><td>{label}</td>
              {(["model", "grid", "quali"] as const).map((m) => <td key={m} className={`n${s[m][k] === best(k, hi) ? " on" : ""}`}>{f(s[m][k])}</td>)}
            </tr>
          ))}</tbody>
        </table></div>
      </section>
      <section>
        <h2>What the model leans on</h2>
        <p className="sub">Average effect of each input on a predicted position (mean absolute SHAP value, in places).</p>
        <div className="bars">{p.importance.map(([f, v]) => (
          <div key={f} style={{ display: "contents" }}>
            <span>{LABEL[f] ?? f}</span><div className="bar" style={{ width: `${(100 * v) / top}%` }} /><span className="mut">{v.toFixed(2)}</span>
          </div>
        ))}</div>
      </section>
      <section>
        <h2>Every race tested</h2>
        <div className="scroll-x"><table className="rounds">
          <thead><tr><th>Race</th><th className="n">Winner</th><th className="n">Podium</th><th className="n">Avg error</th><th className="n hide-sm">Grid order error</th></tr></thead>
          <tbody>{[...p.races].reverse().map((r) => (
            <tr key={`${r.year}-${r.slug}`}>
              <td><a href={`/${r.year}/${r.slug}/#prediction`}>{r.year} {r.name}</a></td>
              <td className="n">{r.metrics.model.winner ? "✓" : <span className="mut">✗</span>}</td>
              <td className="n">{r.metrics.model.podium}/3</td>
              <td className={`n${r.metrics.model.mae <= r.metrics.grid.mae ? " on" : ""}`}>{r.metrics.model.mae.toFixed(2)}</td>
              <td className="n hide-sm mut">{r.metrics.grid.mae.toFixed(2)}</td>
            </tr>
          ))}</tbody>
        </table></div>
      </section>
    </main>
  );
}
