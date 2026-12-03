"use client";
import { useEffect, useState } from "react";
import DriverPick, { type Person } from "@/components/DriverPick";
import Flag from "@/components/Flag";
import { usePair } from "@/components/usePair";
import { career, headToHead, type Row } from "@/lib/h2h";

type File = { t: number[]; r: Row[] };
const DEFAULTS: [string, string] = ["lewis-hamilton", "max-verstappen"];
const raceName = (slug: string) => slug.replace(/^\d+-/, "").split("-").map((w) => w[0].toUpperCase() + w.slice(1)).join(" ");
const pos = (p: number | null) => (p == null ? <span className="mut">–</span> : p);

/** Two drivers' careers side by side, and who beat whom in the races they both started. */
export default function HeadToHead() {
  const [people, setPeople] = useState<Person[] | null>(null);
  const [files, setFiles] = useState<Record<string, File>>({});
  const [err, setErr] = useState(false);
  useEffect(() => {
    fetch("/data/history/people.json").then((r) => (r.ok ? r.json() : Promise.reject())).then(setPeople).catch(() => setErr(true));
  }, []);
  const [pair, setPair] = usePair((id) => !!people?.some((p) => p[0] === id), DEFAULTS);
  const ready = pair && people;
  useEffect(() => {
    if (!ready) return;
    for (const id of pair) {
      if (files[id]) continue;
      fetch(`/data/history/h2h/${id}.json`).then((r) => (r.ok ? r.json() : Promise.reject()))
        .then((f: File) => setFiles((m) => ({ ...m, [id]: f }))).catch(() => setErr(true));
    }
  }, [ready, pair, files]);

  if (err) return <p className="mut">The data could not be loaded.</p>;
  if (!pair || !people) return <p className="mut">Loading…</p>;
  const [a, b] = pair;
  const who = (id: string) => people.find((p) => p[0] === id) ?? [id, id, null];
  const fa = files[a], fb = files[b];
  const pick = (k: 0 | 1) => (id: string) => id !== pair[1 - k] && setPair(k === 0 ? [id, b] : [a, id]);

  return (
    <>
      <div className="filters h2h-pick">
        <DriverPick people={people} value={a} onPick={pick(0)} label="First driver" />
        <span className="mut">vs</span>
        <DriverPick people={people} value={b} onPick={pick(1)} label="Second driver" />
      </div>
      {!fa || !fb ? <p className="mut">Loading…</p> : <Result a={who(a)} b={who(b)} fa={fa} fb={fb} />}
    </>
  );
}

function Result({ a, b, fa, fb }: { a: Person; b: Person; fa: File; fb: File }) {
  const h = headToHead(fa.r, fb.r), ca = career(fa.r, fa.t), cb = career(fb.r, fb.t);
  const name = (p: Person) => <><Flag cc={p[2]} /><a href={`/drivers/${p[0]}/`}>{p[1]}</a></>;
  const line = (label: string, x: number, y: number) => (
    <tr key={label}><td className={`n${x > y ? " on" : ""}`}>{x}</td><td className="mid mut">{label}</td><td className={y > x ? "on" : ""}>{y}</td></tr>
  );
  return (
    <>
      <section>
        <table className="rounds h2h">
          <thead><tr><th className="n">{name(a)}</th><th aria-hidden /><th>{name(b)}</th></tr></thead>
          <tbody>
            {line("Titles", ca.titles, cb.titles)}{line("Wins", ca.wins, cb.wins)}{line("Podiums", ca.podiums, cb.podiums)}
            {line("Poles", ca.poles, cb.poles)}{line("Starts", ca.starts, cb.starts)}{line("Race points", ca.points, cb.points)}
          </tbody>
        </table>
      </section>
      <section>
        <h2>When they raced each other</h2>
        {!h.shared ? <p className="mut">They never started the same Grand Prix.</p> : (
          <>
            <table className="rounds h2h"><tbody>
              {line(`Finished ahead (${h.shared} races)`, h.finish[0], h.finish[1])}
              {line("Qualified ahead", h.quali[0], h.quali[1])}
              {h.mates.races > 0 && line(`As teammates: finished ahead (${h.mates.races} races)`, h.mates.finish[0], h.mates.finish[1])}
              {h.mates.races > 0 && line("As teammates: qualified ahead", h.mates.quali[0], h.mates.quali[1])}
            </tbody></table>
            <div className="scroll-x"><table className="rounds">
              <thead><tr><th>Race</th><th className="n">{a[1].split(" ").at(-1)}</th><th className="n">{b[1].split(" ").at(-1)}</th><th className="n hide-sm">Qualified</th><th /></tr></thead>
              <tbody>{h.rows.map((s) => (
                <tr key={`${s.year}-${s.round}`}>
                  <td><a href={`/${s.year}/${s.slug}/`}>{s.year} {raceName(s.slug)}</a></td>
                  <td className={`n${s.a[4] != null && (s.b[4] == null || s.a[4] < s.b[4]) ? " on" : ""}`}>{pos(s.a[4])}</td>
                  <td className={`n${s.b[4] != null && (s.a[4] == null || s.b[4] < s.a[4]) ? " on" : ""}`}>{pos(s.b[4])}</td>
                  <td className="n hide-sm mut">{s.a[5] ?? "–"} / {s.b[5] ?? "–"}</td>
                  <td>{s.mates && <span className="tag">teammates</span>}</td>
                </tr>
              ))}</tbody>
            </table></div>
          </>
        )}
      </section>
    </>
  );
}
