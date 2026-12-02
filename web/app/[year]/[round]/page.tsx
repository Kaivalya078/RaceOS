import Link from "next/link";
import Hero from "@/components/Hero";
import { getRound, getSummary, headlineSession, roundParams, SESSION_LABEL } from "@/lib/data";
import { fmtDate } from "@/lib/format";

export const dynamicParams = false;
export const generateStaticParams = roundParams;

export default async function WeekendHub(props: PageProps<"/[year]/[round]">) {
  const { year, round } = await props.params;
  const y = Number(year);
  const r = getRound(y, round);
  const head = getSummary(y, round, headlineSession(r));

  return (
    <main className="wrap">
      <Hero
        crumb={<>Round {r.round} <b>/ {r.location}</b> / {fmtDate(r.date)}</>}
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
    </main>
  );
}
