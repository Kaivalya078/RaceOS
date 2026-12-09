import { pageMeta } from "@/lib/data";
import { getStrategyIndex } from "@/lib/history";

export const metadata = pageMeta("Strategy lab: what-if replays – RaceOS",
  "A model that replays every dry Formula 1 race since 2023 and tests other tyre plans, and an honest check of whether it can pick the winning strategy.");

const places = (x: number) => x.toFixed(2);

export default function StrategyPage() {
  const s = getStrategyIndex();
  if (!s) return (
    <main className="wrap" data-section="strategy">
      <div className="hero hero-text"><div><h1>Strategy lab</h1><p className="lede">Not exported yet.</p></div></div>
    </main>
  );
  const v = s.verdict, n = s.races.length;
  const row = (name: string, exact?: number, top3?: number, logp?: number) => (
    <tr key={name}><td>{name}</td><td className="n">{exact != null ? `${exact}/${v!.n}` : ""}</td>
      <td className="n">{top3 != null ? `${top3}/${v!.n}` : ""}</td><td className="n">{logp != null ? logp.toFixed(2) : ""}</td></tr>
  );
  return (
    <main className="wrap" data-section="strategy">
      <div className="hero hero-text"><div>
        <div className="crumb">Strategy lab <b>/ {n} races</b></div>
        <h1>Strategy lab</h1>
        <p className="lede">A model that replays a Formula 1 race with every car on track (tyre wear, dirty air, passing, pit
          stops, safety cars), so you can ask: what if this driver had run a different plan? It replays finishing orders
          to within about a place. It cannot tell you which plan will win, and this page shows both.</p>
      </div></div>
      <dl className="facts">
        <div><dt>Replay error: 20-car model</dt><dd>{places(s.replay.sim)} <small>places per finisher</small></dd></div>
        <div><dt>One car alone on a clear track</dt><dd>{places(s.replay.alone)} <small>places</small></dd></div>
        <div><dt>Everyone keeps their grid slot</dt><dd>{places(s.replay.grid)} <small>places</small></dd></div>
      </dl>
      <p className="sub">Each race is replayed with every car on the plan it really ran, its real pace and the real safety
        cars, then the finishing order is compared with what happened ({s.replay.n.toLocaleString("en")} finishers on the lead lap).
        Traffic settings are learned only from earlier races.</p>
      {v && (
        <section>
          <h2>Can it pick the winning strategy? No.</h2>
          <p className="sub">We also asked the model to choose each car’s plan, then checked whether the winner’s real tyre
            plan was among its picks. Over {v.n} dry 2024–26 races it was not good enough: the simple rules beat it.
            The model’s one setting was chosen on 2023 races only, so none of these races were used to tune it.</p>
          <div className="scroll-x"><table className="rounds">
            <thead><tr><th>Guessing the winner’s plan</th><th className="n">Exact plan</th><th className="n">In the top 3</th><th className="n">Avg log-prob</th></tr></thead>
            <tbody>
              {row("20-car model picks its plans", v.sim.top1, v.sim.top3, v.sim.logp)}
              {row("One-car model (earlier version)", v.phase_a)}
              {row("Always Medium → Hard", v.mh)}
              {row("Always Medium-Hard, Medium-Hard-Hard or Medium-Medium-Hard", undefined, v.top3_fixed)}
              {row("The most common plan in earlier races", v.mode)}
              {row("Earlier races only (no model)", undefined, undefined, v.hist_logp)}
            </tbody>
          </table></div>
          <p className="sub">Log-prob is how much probability a method gave each driver’s real plan (closer to zero is better).
            Medium → Hard won about {Math.round((100 * v.mh) / v.n)}% of these races, which is hard to beat: safety cars and
            team calls decide a lot of races and are not in the data. The “always” rows were picked after seeing the
            results, so they are flattering to the baselines.</p>
        </section>
      )}
      <section>
        <h2>What the what-if can and cannot tell you</h2>
        <p className="sub">Open any race below and pick a driver. The table moves that driver onto other plans and keeps
          everyone else as they really ran. The model replays a finishing place to within about one place, so a gap
          smaller than half a place is shown as “about the same”. Treat the rest as an informed guess, not a verdict on
          the team’s call. <a href="https://github.com/Kaivalya078/RaceOS/tree/main/app/strategy">Source code →</a></p>
      </section>
      <section>
        <h2>Every replayed race</h2>
        <div className="scroll-x"><table className="rounds">
          <thead><tr><th>Race</th><th className="n">Replay error (places)</th></tr></thead>
          <tbody>{[...s.races].reverse().map((r) => (
            <tr key={`${r.year}-${r.slug}`}>
              <td><a href={`/${r.year}/${r.slug}/#what-if`}>{r.year} {r.name}</a></td>
              <td className="n">{r.sim_error != null ? places(r.sim_error) : ""}</td>
            </tr>
          ))}</tbody>
        </table></div>
      </section>
    </main>
  );
}
