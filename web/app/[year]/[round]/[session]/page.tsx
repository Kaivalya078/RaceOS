import type { Metadata } from "next";
import Facts from "@/components/Facts";
import Hero from "@/components/Hero";
import ResultsTable, { type PracticeExtra } from "@/components/ResultsTable";
import SessionNav from "@/components/SessionNav";
import BumpChart from "@/components/charts/BumpChart";
import GainedLost from "@/components/charts/GainedLost";
import {
  getLaps, getRound, getSummary, isQualiLike, isRaceLike, pageMeta, SESSION_LABEL, sessionParams, type Laps, type SessionSlug,
} from "@/lib/data";
import { fmtDate } from "@/lib/format";
import { gainedLost, positionsByLap } from "@/lib/positions";

export const dynamicParams = false;
export const generateStaticParams = sessionParams;

export async function generateMetadata(props: PageProps<"/[year]/[round]/[session]">): Promise<Metadata> {
  const { year, round, session } = await props.params;
  const s = getSummary(Number(year), round, session as SessionSlug);
  return pageMeta(`${s.name} ${SESSION_LABEL[s.session]} – RaceOS`, s.story);
}

function practiceExtra(laps: Laps): PracticeExtra {
  const out: PracticeExtra = {};
  const best: Record<string, number> = {};
  laps.driver.forEach((d, i) => {
    const t = laps.time[i];
    out[d] ??= { compound: null, laps: 0 };
    out[d].laps++;
    if (t != null && t < (best[d] ?? Infinity)) {
      best[d] = t;
      out[d].compound = laps.compound[i];
    }
  });
  return out;
}

export default async function SessionOverview(props: PageProps<"/[year]/[round]/[session]">) {
  const { year, round, session: raw } = await props.params;
  const y = Number(year);
  const session = raw as SessionSlug;
  const r = getRound(y, round);
  const s = getSummary(y, round, session);
  const laps = getLaps(y, round, session);
  const race = isRaceLike(session);

  return (
    <main className="wrap" data-section="season">
      <Hero
        crumb={<>Round {r.round} <b>/ {r.location}</b> / {SESSION_LABEL[session]}, {fmtDate(s.date)}</>}
        name={s.name} story={s.story} circuit={s.circuit} location={r.location}
      />
      <SessionNav year={y} round={round} session={session} view="overview" />
      <Facts summary={s} lapsRun={race ? Math.max(0, ...laps.lap) : laps.lap.length} />

      {race && (
        <section>
          <h2>Running order, lap by lap</h2>
          <p className="sub">Point at a line to follow one driver. Dashed lines are the second driver of each team.</p>
          <BumpChart positions={positionsByLap(laps)} results={s.results} />
        </section>
      )}

      <section className={race ? "split" : undefined}>
        <div>
          <h2>{race ? "Classification" : isQualiLike(session) ? "Qualifying" : "Fastest laps"}</h2>
          <p className="sub">
            {race ? "Finishing order with places gained or lost from the grid."
              : isQualiLike(session) ? "Best time in each part of qualifying, and the gap to pole."
                : "Each driver's fastest lap of the session, the tyre it was set on, and laps run."}
          </p>
          <div className="scroll-x">
            <ResultsTable results={s.results} session={session} practice={race || isQualiLike(session) ? undefined : practiceExtra(laps)} />
          </div>
        </div>
        {race && (
          <div>
            <h2>Places gained and lost</h2>
            <p className="sub">Grid slot to finishing position. Pit-lane starters count from the back of the grid.</p>
            <GainedLost deltas={gainedLost(s.results)} />
          </div>
        )}
      </section>
    </main>
  );
}
