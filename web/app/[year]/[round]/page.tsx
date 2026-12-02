import Link from "next/link";
import CircuitOutline from "@/components/CircuitOutline";
import { getRound, getSummary, headlineSession, roundParams, SESSION_LABEL } from "@/lib/data";
import { fmtDate, splitEventName } from "@/lib/format";

export const dynamicParams = false;
export const generateStaticParams = roundParams;

export default async function WeekendHub(props: PageProps<"/[year]/[round]">) {
  const { year, round } = await props.params;
  const y = Number(year);
  const r = getRound(y, round);
  const head = getSummary(y, round, headlineSession(r));
  const [title, suffix] = splitEventName(r.name);

  return (
    <main className="wrap">
      <div className="hero">
        <div>
          <div className="crumb">Round {r.round} <b>/ {r.location}</b> / {fmtDate(r.date)}</div>
          <h1>{title}{suffix && <><br />{suffix}</>}</h1>
          <p className="lede">{head.story}</p>
        </div>
        <figure className="trackbox">
          <CircuitOutline circuit={head.circuit} />
          <figcaption>{r.location}, {(head.circuit.length / 1000).toFixed(3)} km</figcaption>
        </figure>
      </div>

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
