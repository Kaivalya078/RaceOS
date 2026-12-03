import type { Metadata } from "next";
import Flag from "@/components/Flag";
import Who from "@/components/Who";
import { pageMeta } from "@/lib/data";
import { ccOf, getNation, nameOf, nationParams, type HNation } from "@/lib/history";

export const dynamicParams = false;
export const generateStaticParams = nationParams;

export async function generateMetadata(props: PageProps<"/nations/[id]">): Promise<Metadata> {
  const n = getNation((await props.params).id);
  return pageMeta(`${n.name} in Formula 1 – RaceOS`, `${n.name}'s Formula 1 drivers, teams, wins and titles.`);
}

const yrs = (e: { from: number | null; to: number | null }) => e.from == null ? "" : e.from === e.to ? e.from : `${e.from}–${e.to}`;

function Entries({ rows, teams }: { rows: HNation["drivers"]; teams?: boolean }) {
  return (
    <div className="scroll-x"><table className="rounds">
      <thead><tr><th>{teams ? "Team" : "Driver"}</th><th className="n">Years</th><th className="n">Wins</th><th className="n">Titles</th></tr></thead>
      <tbody>{rows.map((r) => (
        <tr key={r.id}>
          <td><Who id={r.id} name={nameOf(r.id)} cc={ccOf(r.id)} team={teams} /></td>
          <td className="n yrs">{yrs(r)}</td><td className="n">{r.wins || ""}</td><td className="n">{r.titles || ""}</td>
        </tr>
      ))}</tbody>
    </table></div>
  );
}

export default async function NationPage(props: PageProps<"/nations/[id]">) {
  const n = getNation((await props.params).id);
  const wins = n.drivers.reduce((s, d) => s + d.wins, 0), titles = n.drivers.reduce((s, d) => s + d.titles, 0);
  return (
    <main className="wrap" data-section="nations">
      <div className="hero hero-text"><div>
        <div className="crumb"><a href="/nations/">Nations</a> <b>/ {n.name}</b></div>
        <h1><Flag cc={n.cc} />{n.name}</h1>
        <p className="lede">{n.drivers.length} driver{n.drivers.length === 1 ? "" : "s"}, {wins} win{wins === 1 ? "" : "s"}, {titles} title{titles === 1 ? "" : "s"}.</p>
      </div></div>
      <section><h2>Drivers</h2><Entries rows={n.drivers} /></section>
      {n.teams.length > 0 && <section><h2>Teams</h2><Entries rows={n.teams} teams /></section>}
      {n.home.length > 0 && (
        <section><h2>Home wins</h2>
          <p className="sub">Grands Prix in {n.name} won by a driver from {n.name}.</p>
          <ul className="plain">{n.home.map((h) => (
            <li key={`${h.year}-${h.slug}`}><a href={`/${h.year}/${h.slug}/`}>{h.year} {h.name}</a> · <Who id={h.winner} name={nameOf(h.winner)} cc={ccOf(h.winner)} /></li>
          ))}</ul>
        </section>
      )}
    </main>
  );
}
