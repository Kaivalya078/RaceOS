import Flag from "@/components/Flag";
import type { Metadata } from "next";
import CircuitOutline from "@/components/CircuitOutline";
import { getSummary, pageMeta, type SessionSlug } from "@/lib/data";
import { ccOf, getCircuit, getCircuits, nameOf } from "@/lib/history";

export const dynamicParams = false;
export const generateStaticParams = () => getCircuits().map((c) => ({ id: c.id }));

const word = (s: string) => s.charAt(0) + s.slice(1).toLowerCase().replace(/_/g, " ");

export async function generateMetadata(props: PageProps<"/circuits/[id]">): Promise<Metadata> {
  const c = getCircuit((await props.params).id);
  const held = c.races.filter((r) => r.run).length;
  return pageMeta(`${c.name} – F1 circuit – RaceOS`, `${c.place}, ${c.country}. ${held} world championship races.`);
}

export default async function CircuitPage(props: PageProps<"/circuits/[id]">) {
  const c = getCircuit((await props.params).id);
  const outline = c.outline ? getSummary(c.outline.year, c.outline.slug, c.outline.session as SessionSlug).circuit : null;
  const held = c.races.filter((r) => r.run);
  const facts: [string, string | number][] = [
    ["Length", `${c.length.toFixed(3)} km`], ["Turns", c.turns], ["Type", word(c.type)],
    ["Direction", word(c.direction)], ["Races", held.length],
  ];
  return (
    <main className="wrap" data-section="circuits">
      <div className={outline ? "hero" : "hero hero-text"}>
        <div>
          <div className="crumb"><a href="/circuits/">Circuits</a> <b>/ {c.place}</b> / <Flag cc={c.cc} />{c.country}</div>
          <h1>{c.name}</h1>
          <p><a href={`/compare-circuits/?a=${c.id}&b=${c.id === "monza" ? "monaco" : "monza"}`}>Compare with another circuit →</a></p>
        </div>
        {outline && (
          <figure className="trackbox">
            <CircuitOutline circuit={outline} />
            <figcaption>Layout from the {c.outline!.year} race weekend</figcaption>
          </figure>
        )}
      </div>
      <dl className="facts">{facts.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
      <section>
        <h2>Every race here</h2>
        <div className="scroll-x"><table className="rounds">
          <thead><tr><th>Year</th><th>Winner</th></tr></thead>
          <tbody>
            {[...c.races].reverse().map((r) => (
              <tr key={`${r.year}-${r.round}`}>
                <td><a href={`/${r.year}/${r.slug}/`}>{r.year}</a></td>
                <td>{r.winner ? <><Flag cc={ccOf(r.winner)} /><a href={`/drivers/${r.winner}/`}>{nameOf(r.winner)}</a></> : <span className="mut">Not run yet</span>}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
      </section>
    </main>
  );
}
