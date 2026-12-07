import { pageMeta } from "@/lib/data";
import { getPredictor, nameOf } from "@/lib/history";

export const metadata = pageMeta("Race predictor: every call it made – RaceOS",
  "Two Formula 1 race calls every weekend, one after practice and one after qualifying, each checked against the result.");

const pct = (p: number) => `${Math.round(p * 100)}%`;
const count = (winPct: number, n: number) => Math.round((winPct * n) / 100);

export default function PredictorPage() {
  const p = getPredictor();
  const n = p.races.length, s = p.summary;
  const hits = (c: "fri" | "sat") => p.races.filter((r) => r[c]?.driver === r.winner).length;
  const sure = p.sure.sat;
  const better = s.sat.model.mae < s.sat.grid.mae && s.fri.model.mae < s.fri.fastest.mae;
  const verdict = !better ? "" : s.sat.model.winner < s.sat.grid.winner
    ? " It reads the whole order better than the simple rules; picking the winner is where they still win."
    : " It beats the simple rules on both the order and the winner.";
  return (
    <main className="wrap" data-section="predictor">
      <div className="hero hero-text"><div>
        <div className="crumb">Predictor <b>/ {n} races</b> / {p.years.join("–")}</div>
        <h1>Race predictor</h1>
        <p className="lede">Two calls every race weekend: one after practice, one after qualifying. Each is made by a model
          that only knew the races before it. Here is every call it made, and how often it was right.</p>
      </div></div>
      <dl className="facts">
        <div><dt>Saturday winner calls</dt><dd>{hits("sat")}/{n} <small>grid P1 won {count(s.sat.grid.winner, n)}</small></dd></div>
        <div><dt>Friday winner calls</dt><dd>{hits("fri")}/{n} <small>fastest in practice won {count(s.fri.fastest.winner, n)}</small></dd></div>
        <div><dt>When it was 60%+ sure</dt><dd>{sure.hit}/{sure.n} <small>Saturday calls came true</small></dd></div>
      </dl>
      <p className="sub">Saturday: off by {s.sat.model.mae} places per driver on average (finish = grid: {s.sat.grid.mae}).
        Friday: {s.fri.model.mae} (finish = fastest in practice: {s.fri.fastest.mae}).{verdict}</p>
      {p.next && <section className="panel"><b>Next race:</b>{" "}
        <a href={`/${p.next.year}/${p.next.slug}/#prediction`}>{p.next.year} {p.next.name}: {p.next.calls.includes("sat") ? "Friday and Saturday calls" : "Friday call"} →</a>
      </section>}
      <section>
        <h2>Every call</h2>
        <div className="scroll-x"><table className="rounds">
          <thead><tr><th>Race</th><th className="hide-sm">Friday call</th><th>Saturday call</th><th>Winner</th></tr></thead>
          <tbody>{[...p.races].reverse().map((r) => (
            <tr key={`${r.year}-${r.slug}`}>
              <td><a href={`/${r.year}/${r.slug}/#prediction`}>{r.year} {r.name}</a></td>
              <td className="hide-sm">{r.fri && <>{nameOf(r.fri.driver)} <span className={r.fri.driver === r.winner ? "up" : "down"}>{r.fri.driver === r.winner ? "✓" : "✗"}</span></>}</td>
              <td>{r.sat && <>{nameOf(r.sat.driver)} <span className="mut">{pct(r.sat.p)}</span> <span className={r.sat.driver === r.winner ? "up" : "down"}>{r.sat.driver === r.winner ? "✓" : "✗"}</span></>}</td>
              <td>{nameOf(r.winner)}</td>
            </tr>
          ))}</tbody>
        </table></div>
      </section>
      <section>
        <h2>How it works</h2>
        <p className="sub">The Friday call uses practice pace (one-lap and long-run, relative to the fastest car) plus recent
          form. The Saturday call adds the grid and the gap to pole. Each driver gets a strength score, and 10,000 simulated
          races turn those scores into chances to win, finish on the podium and score points. Every race here was
          predicted by models trained only on earlier races. <a href="https://github.com/Kaivalya078/RaceOS/tree/main/app/predictor">Source code →</a></p>
      </section>
    </main>
  );
}
