import Flag from "@/components/Flag";
import TeamBadge, { Stripe } from "@/components/TeamBadge";
import Weekend, { type Podium, type WRound } from "@/components/Weekend";
import { pageMeta } from "@/lib/data";
import { ccOf, getRace, getSeason, getSeasons, nameOf } from "@/lib/history";

export const metadata = pageMeta("RaceOS – Formula 1 live: next race, standings, Hopium",
  "Countdown to the next Formula 1 weekend with session times in your timezone, the weather, and both championships.");

const fmtPts = (v: number) => (Number.isInteger(v) ? String(v) : v.toFixed(1));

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

  return (
    <main className="wrap" data-section="live">
      <h1 className="sr-only">RaceOS live</h1>
      <div className="live">
        <div className="live-col">
          <Weekend year={year} rounds={rounds} podium={podium} />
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
