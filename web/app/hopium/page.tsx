import Flag from "@/components/Flag";
import HopiumScenario, { type Battle } from "@/components/HopiumScenario";
import TeamBadge, { Stripe } from "@/components/TeamBadge";
import { pageMeta } from "@/lib/data";
import { ccOf, getSeason, getSeasons, nameOf, type HSeason } from "@/lib/history";
import { liveBattles, maxLeft, ranges, type Range } from "@/lib/hopium";

export const metadata = pageMeta("Hopium calculator – who can still win the F1 title – RaceOS",
  "Who can still win the Formula 1 drivers' and constructors' championships, and what results it would take.");

const ord = (n: number) => `P${n}`;

function tag(r: Range, final: boolean) {
  if (r.best === r.worst) return r.best === 1 ? ["Champion", "live-tag"] : [final ? `Final ${ord(r.best)}` : `${ord(r.best)} locked`, ""];
  // Only fights for the top three get the loud red tag; the rest stay quiet so the page isn't a wall of red.
  return [`${ord(r.best)}–${ord(r.worst)}${r.best <= 3 ? ` fight${r.countback ? " · countback" : ""}` : ""}`, r.best <= 3 ? "fight" : ""];
}

function battlesFor(s: HSeason, kind: "drivers" | "constructors", rs: Range[]): Battle[] {
  // Fights below P10 (drivers on no or few points) aren't worth a scenario.
  return liveBattles(rs).filter((ids) => rs.find((r) => r.id === ids[0])!.best <= 10).map((ids) => {
    if (kind === "drivers") {
      const entries = ids.map((id) => { const d = s.drivers.find((x) => x.driver === id)!; return { id, pts: d.pts, name: nameOf(id), team: d.team }; });
      return { label: `${ord(rs.find((r) => r.id === ids[0])!.best)}: ${entries.map((e) => e.name).join(" vs ")}`, entries,
        cars: entries.map((e) => ({ key: e.id, entry: e.id, name: e.name, team: e.team })) };
    }
    const entries = ids.map((id) => ({ id, pts: s.constructors.find((c) => c.constructor === id)!.pts, name: nameOf(id), team: id }));
    const cars = ids.flatMap((id) => s.drivers.filter((d) => d.team === id).slice(0, 2)
      .map((d) => ({ key: d.driver, entry: id, name: nameOf(d.driver), team: id })));
    return { label: `${ord(rs.find((r) => r.id === ids[0])!.best)}: ${entries.map((e) => e.name).join(" vs ")}`, entries, cars };
  });
}

function Board({ s, kind }: { s: HSeason; kind: "drivers" | "constructors" }) {
  const left = maxLeft(s.calendar, kind === "drivers" ? 1 : 2);
  const rows = kind === "drivers"
    ? s.drivers.map((d) => ({ id: d.driver, pts: d.pts, team: d.team }))
    : s.constructors.map((c) => ({ id: c.constructor, pts: c.pts, team: c.constructor }));
  const rs = ranges(rows, left);
  const battles = battlesFor(s, kind, rs);
  const unrun = s.calendar.filter((r) => !r.run).map((r) => ({ name: r.name, sprint: r.sprint }));
  return (
    <section id={kind} className="hop">
      <h2>{kind === "drivers" ? "Drivers" : "Constructors"}</h2>
      <p className="sub">{left ? `${left} points still available to each ${kind === "drivers" ? "driver" : "team"} over ${unrun.length} race${unrun.length > 1 ? "s" : ""}.`
        : "Season over: these are the final positions."}</p>
      <div className="hop-grid">
        <div className="panel">
          <div className="k">Who can still finish where</div>
          <table className="rounds mini">
            <tbody>
              {rows.map((row, i) => {
                const r = rs[i];
                const [t, cls] = tag(r, !left);
                const out = left > 0 && r.best === r.worst && r.best !== 1;
                return (
                  <tr key={row.id} className={out ? "out" : undefined}>
                    <Stripe id={row.team} />
                    <td>{kind === "drivers" ? <Flag cc={ccOf(row.id)} /> : <><TeamBadge id={row.id} name={nameOf(row.id)} /> </>}
                      <a href={`/${kind}/${row.id}/`}>{nameOf(row.id)}</a></td>
                    <td className="n pts">{row.pts}</td>
                    <td className="n"><span className={`tag ${cls}`}>{t}</span></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        {left > 0 && (battles.length
          ? <HopiumScenario battles={battles} rounds={unrun} />
          : <div className="panel"><div className="k">Build the result</div><p className="mut">Every position is settled.</p></div>)}
      </div>
    </section>
  );
}

export default function Hopium() {
  const s = getSeason(getSeasons().at(-1)!.year);
  return (
    <main className="wrap" data-section="hopium">
      <div className="hero hero-text"><div>
        <div className="crumb">Hopium <b>/ {s.year}</b> / current season</div>
        <h1>Hopium calculator</h1>
        <p className="lede">Who can still win, and what it would take. Change the finishes to see who ends ahead.</p>
      </div></div>
      <nav className="tabs jump" aria-label="Championship"><a href="#drivers">Drivers</a><a href="#constructors">Constructors</a></nav>
      <Board s={s} kind="drivers" />
      <Board s={s} kind="constructors" />
    </main>
  );
}
