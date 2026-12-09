import type { Metadata } from "next";
import Hero from "@/components/Hero";
import RaceTabs from "@/components/RaceTabs";
import { findRound, getSummary, headlineSession, pageMeta, roundParams, SESSION_LABEL } from "@/lib/data";
import { fmtDate, splitEventName } from "@/lib/format";
import { getPrediction, getRace, getWhatIf, ccOf, nameOf, type HPrediction, type HRace, type HWhatIf } from "@/lib/history";

export const dynamicParams = false;
export const generateStaticParams = roundParams;

function winnerLine(race: HRace): string {
  const w = race.results.find((r) => r.pos === 1);
  return w ? `${nameOf(w.driver)} won the ${race.year} ${race.name} for ${nameOf(w.constructor)}.` : "";
}

/** Names for every driver and constructor the race tables show (resolved at build time). */
function namesFor(race: HRace, p?: HPrediction | null, w?: HWhatIf | null): Record<string, string> {
  const ids = [race.results, race.sprint, race.qualifying, race.grid, race.pit_stops, ...Object.values(race.practice)]
    .flat().flatMap((r) => [r.driver, r.constructor]).filter((x): x is string => !!x)
    .concat((p?.rows ?? []).flatMap((r) => [r.driver, r.team]), (w?.drivers ?? []).map((r) => r.driver));
  return Object.fromEntries([...new Set(ids)].map((id) => [id, nameOf(id)]));
}
const flagsFor = (race: HRace, p?: HPrediction | null, w?: HWhatIf | null): Record<string, string | null> =>
  Object.fromEntries(Object.keys(namesFor(race, p, w)).map((id) => [id, ccOf(id)]));

export async function generateMetadata(props: PageProps<"/[year]/[round]">): Promise<Metadata> {
  const { year, round } = await props.params;
  const r = findRound(Number(year), round);
  if (r) return pageMeta(`${r.name} ${year} – RaceOS`, getSummary(Number(year), round, headlineSession(r)).story);
  const race = getRace(Number(year), round);
  return pageMeta(`${race.name} ${year} – RaceOS`, winnerLine(race) || `${race.name} ${year}: not run yet.`);
}

export default async function WeekendHub(props: PageProps<"/[year]/[round]">) {
  const { year, round } = await props.params;
  const y = Number(year);
  const r = findRound(y, round);
  const race = getRace(y, round);
  const pred = getPrediction(y, round);
  const whatIf = getWhatIf(y, round);

  if (r) {
    const head = getSummary(y, round, headlineSession(r));
    return (
      <main className="wrap" data-section="season">
        <Hero
          crumb={<><a href={`/${year}/`}>{year}</a> / Round {r.round} <b>/ {r.location}</b> / {fmtDate(r.date)}</>}
          name={r.name} story={head.story} circuit={head.circuit} location={r.location}
        />
        <section>
          <h2>Sessions</h2>
          <ul className="slist">
            {r.sessions.map((s) => (
              <li key={s}>
                <a href={`/${year}/${round}/${s}/`}>
                  <b>{SESSION_LABEL[s]}</b>
                  <span className="mut">{getSummary(y, round, s).story || "No summary for this session."}</span>
                </a>
              </li>
            ))}
          </ul>
        </section>
        <RaceTabs race={race} names={namesFor(race, pred, whatIf)} flags={flagsFor(race, pred, whatIf)} prediction={pred} whatIf={whatIf} />
      </main>
    );
  }

  return (
    <main className="wrap" data-section="season">
      <div className="hero hero-text">
        <div>
          <div className="crumb"><a href={`/${year}/`}>{year}</a> / Round {race.round} <b>/ <a href={`/circuits/${race.circuit.id}/`}>{race.circuit.name}</a></b> / {fmtDate(race.date)}</div>
          <h1>{splitEventName(race.name)[0]}{splitEventName(race.name)[1] && <><br />{splitEventName(race.name)[1]}</>}</h1>
          <p className="lede">{race.run ? winnerLine(race) : "Not run yet."}</p>
        </div>
      </div>
      <RaceTabs race={race} names={namesFor(race, pred, whatIf)} flags={flagsFor(race, pred, whatIf)} prediction={pred} whatIf={whatIf} />
    </main>
  );
}
