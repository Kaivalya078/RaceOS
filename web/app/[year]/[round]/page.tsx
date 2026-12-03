import type { Metadata } from "next";
import Link from "next/link";
import Hero from "@/components/Hero";
import RaceTabs from "@/components/RaceTabs";
import { findRound, getSummary, headlineSession, pageMeta, roundParams, SESSION_LABEL } from "@/lib/data";
import { fmtDate, splitEventName } from "@/lib/format";
import { getRace, nameOf, type HRace } from "@/lib/history";

export const dynamicParams = false;
export const generateStaticParams = roundParams;

function winnerLine(race: HRace): string {
  const w = race.results.find((r) => r.pos === 1);
  return w ? `${nameOf(w.driver)} won the ${race.year} ${race.name} for ${nameOf(w.constructor)}.` : "";
}

/** Names for every driver and constructor the race tables show (resolved at build time). */
function namesFor(race: HRace): Record<string, string> {
  const ids = [race.results, race.sprint, race.qualifying, race.grid, race.pit_stops, ...Object.values(race.practice)]
    .flat().flatMap((r) => [r.driver, r.constructor]).filter((x): x is string => !!x);
  return Object.fromEntries([...new Set(ids)].map((id) => [id, nameOf(id)]));
}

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

  if (r) {
    const head = getSummary(y, round, headlineSession(r));
    return (
      <main className="wrap">
        <Hero
          crumb={<><Link href={`/${year}/`}>{year}</Link> / Round {r.round} <b>/ {r.location}</b> / {fmtDate(r.date)}</>}
          name={r.name} story={head.story} circuit={head.circuit} location={r.location}
        />
        <section>
          <h2>Sessions</h2>
          <ul className="slist">
            {r.sessions.map((s) => (
              <li key={s}>
                <Link href={`/${year}/${round}/${s}/`}>
                  <b>{SESSION_LABEL[s]}</b>
                  <span className="mut">{getSummary(y, round, s).story || "No summary for this session."}</span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
        <RaceTabs race={race} names={namesFor(race)} />
      </main>
    );
  }

  return (
    <main className="wrap">
      <div className="hero hero-text">
        <div>
          <div className="crumb"><Link href={`/${year}/`}>{year}</Link> / Round {race.round} <b>/ <Link href={`/circuits/${race.circuit.id}/`}>{race.circuit.name}</Link></b> / {fmtDate(race.date)}</div>
          <h1>{splitEventName(race.name)[0]}{splitEventName(race.name)[1] && <><br />{splitEventName(race.name)[1]}</>}</h1>
          <p className="lede">{race.run ? winnerLine(race) : "Not run yet."}</p>
        </div>
      </div>
      <RaceTabs race={race} names={namesFor(race)} />
    </main>
  );
}
