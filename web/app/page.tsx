import Flag from "@/components/Flag";
import TeamBadge, { Stripe } from "@/components/TeamBadge";
import Weekend, { type Opener, type Podium, type WRound } from "@/components/Weekend";
import { pageMeta } from "@/lib/data";
import { ccOf, getPrediction, getPredictor, getRace, getSeason, getSeasons, nameOf, type HSeason } from "@/lib/history";
import { liveBattles, maxLeft, ranges } from "@/lib/hopium";

export const metadata = pageMeta("RaceOS – Formula 1 live: next race, standings, Hopium",
  "Countdown to the next Formula 1 weekend with session times in your timezone, the weather, and both championships.");

const fmtPts = (v: number) => (Number.isInteger(v) ? String(v) : v.toFixed(1));

/** The most interesting fight still on: drivers first, then constructors. */
function teaser(s: HSeason): { text: string; anchor: string } | null {
  const sets = [
    { kind: "drivers", label: "drivers", rows: s.drivers.map((d) => ({ id: d.driver, pts: d.pts })), left: maxLeft(s.calendar, 1) },
    { kind: "constructors", label: "constructors", rows: s.constructors.map((c) => ({ id: c.constructor, pts: c.pts })), left: maxLeft(s.calendar, 2) },
  ];
  for (const x of sets) {
    if (!x.left) continue;
    const rs = ranges(x.rows, x.left);
    const fight = liveBattles(rs)[0];
    if (!fight) continue;
    const pts = fight.map((id) => x.rows.find((r) => r.id === id)!.pts);
    const best = rs.find((r) => r.id === fight[0])!.best;
    const names = fight.map(nameOf).join(fight.length > 2 ? ", " : " and ");
    const level = pts.every((p) => p === pts[0]);
    return { anchor: x.kind, text: `P${best} in the ${x.label}: ${names}${level ? ` level on ${pts[0]}` : ` (${pts.join(", ")} points)`}` };
  }
  return null;
}

// Update once a year when F1 publishes the next calendar; ignored once that season is in the data.
const OPENER: Opener = { year: 2027, name: "Bahrain Grand Prix", cc: "bh", circuit: "Bahrain International Circuit",
  start: "2027-03-12", end: "2027-03-14" };

export default function Live() {
  const year = getSeasons().at(-1)!.year;
  const s = getSeason(year);
  const rounds: WRound[] = s.calendar.filter((r) => !r.run && r.sessions.length).map((r) => ({
    round: r.round, name: r.name, slug: r.slug, cc: r.cc, circuit: r.circuit.name, lat: r.lat, lng: r.lng, date: r.date,
    sessions: r.sessions,
  }));
  const last = s.calendar.filter((r) => r.run).at(-1);
  const podium: Podium | null = last ? {
    round: last.round, name: last.name, slug: last.slug,
    top: getRace(year, last.slug).results.slice(0, 3).map((x) => ({ id: x.driver, name: nameOf(x.driver), cc: ccOf(x.driver) })),
  } : null;

  const hope = teaser(s);
  const nx = getPredictor().next;
  const pred = nx ? getPrediction(nx.year, nx.slug) : null;
  return (
    <main className="wrap" data-section="live">
      <h1 className="sr-only">RaceOS live</h1>
      <div className="live">
        <div className="live-col">
          <Weekend year={year} rounds={rounds} podium={podium} opener={OPENER} />
          {nx && pred && (
            <div className="panel next-pred">
              <div className="k">{nx.calls.includes("sat") ? "Saturday call" : "Friday call"} · {nx.name}</div>
              <ol>{pred.rows.slice(0, 5).map((r) => (
                <li key={r.driver}><Flag cc={ccOf(r.driver)} /><a href={`/drivers/${r.driver}/`}>{nameOf(r.driver)}</a>
                  <span className="mut"> · win {Math.round((r.sat ?? r.fri)!.p_win * 100)}%</span></li>
              ))}</ol>
              <a className="more" href={`/${nx.year}/${nx.slug}/#prediction`}>Full prediction →</a>
            </div>
          )}
          {hope && (
            <a className="panel hope" href={`/hopium/#${hope.anchor}`}>
              <div className="k">Hopium</div>
              <b>{hope.text}</b>
              <span className="more">Open the calculator →</span>
            </a>
          )}
        </div>
        <div className="live-col">
          <div className="panel">
            <div className="k">Drivers · {year}</div>
            <table className="rounds mini">
              <tbody>
                {s.drivers.slice(0, 5).map((d) => (
                  <tr key={d.driver}>
                    <Stripe id={d.team} />
                    <td className="n">{d.pos_text}</td>
                    <td><Flag cc={ccOf(d.driver)} /><a href={`/drivers/${d.driver}/`}>{nameOf(d.driver)}</a>
                      {d.champion && <span className="tag live-tag">Champion</span>}</td>
                    <td className="hide-sm"><TeamBadge id={d.team} name={nameOf(d.team)} /></td>
                    <td className="n pts">{fmtPts(d.pts)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <a className="more" href={`/${year}/`}>Full standings →</a>
          </div>
          <div className="panel">
            <div className="k">Constructors · {year}</div>
            <table className="rounds mini">
              <tbody>
                {s.constructors.slice(0, 5).map((c) => (
                  <tr key={c.constructor}>
                    <Stripe id={c.constructor} />
                    <td className="n">{c.pos_text}</td>
                    <td><TeamBadge id={c.constructor} name={nameOf(c.constructor)} />{" "}
                      <a href={`/constructors/${c.constructor}/`}>{nameOf(c.constructor)}</a>
                      {c.champion && <span className="tag live-tag">Champion</span>}</td>
                    <td className="n pts">{fmtPts(c.pts)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <a className="more" href={`/${year}/`}>Full standings →</a>
          </div>
        </div>
      </div>
    </main>
  );
}
