"use client";
import { useEffect, useState, useSyncExternalStore } from "react";
import Replay from "@/components/replay/Replay";
import { replayDrivers, type Pickable } from "@/lib/compare";
import type { Summary } from "@/lib/data";

export type Opt = { year: number; rounds: { slug: string; name: string; sessions: { slug: string; label: string }[] }[] };
type Sel = { y: number; r: string; s: string };
type Loaded = { path: string; title: string; drivers: Pickable[]; summary: Summary };

const noop = () => () => {};

/** Pick any race weekend and session with telemetry, then replay two drivers' fastest laps side by side.
 *  The choice lives in the URL (?y=2026&r=22-qatar&s=race&a=ANT&b=RUS) so it can be shared. */
export default function ComparePicker({ options, initial }: { options: Opt[]; initial: Sel }) {
  const search = useSyncExternalStore(noop, () => location.search, () => "");
  const [picked, setPicked] = useState<Sel | null>(null);
  const q = new URLSearchParams(search);
  const fromUrl = { y: Number(q.get("y")) || initial.y, r: q.get("r") ?? initial.r, s: q.get("s") ?? initial.s };
  const want = picked ?? fromUrl;
  const season = options.find((o) => o.year === want.y) ?? options[0];
  const round = season.rounds.find((r) => r.slug === want.r) ?? season.rounds.at(-1)!;
  const session = round.sessions.find((s) => s.slug === want.s) ?? round.sessions.at(-1)!;
  const path = `/data/${season.year}/${round.slug}/${session.slug}`;
  const [loaded, setLoaded] = useState<Loaded | { path: string; error: true } | null>(null);

  useEffect(() => {
    let live = true;
    fetch(`${path}/summary.json`).then((x) => (x.ok ? x.json() : Promise.reject()))
      .then((s: Summary) => live && setLoaded({ path, title: `${s.name} · ${session.label}`, drivers: replayDrivers(s), summary: s }))
      .catch(() => live && setLoaded({ path, error: true }));
    return () => { live = false; };
  }, [path, session.label]);

  const choose = (next: Sel) => {
    const s = options.find((o) => o.year === next.y)!;
    const r = s.rounds.find((x) => x.slug === next.r) ?? s.rounds.at(-1)!;
    const ses = r.sessions.find((x) => x.slug === next.s) ?? r.sessions.find((x) => x.slug === "race") ?? r.sessions.at(-1)!;
    const sel = { y: s.year, r: r.slug, s: ses.slug };
    setPicked(sel);
    history.replaceState(null, "", `?y=${sel.y}&r=${sel.r}&s=${sel.s}`); // new session: drivers reset to its top two
  };

  const ready = loaded && loaded.path === path ? loaded : null;
  return (
    <>
      <div className="filters compare-pick">
        <select className="pick" aria-label="Season" value={season.year}
          onChange={(e) => choose({ y: Number(e.target.value), r: "", s: "race" })}>
          {options.map((o) => <option key={o.year} value={o.year}>{o.year}</option>)}
        </select>
        <select className="pick" aria-label="Race weekend" value={round.slug}
          onChange={(e) => choose({ y: season.year, r: e.target.value, s: session.slug })}>
          {season.rounds.map((r) => <option key={r.slug} value={r.slug}>{r.name}</option>)}
        </select>
        <select className="pick" aria-label="Session" value={session.slug}
          onChange={(e) => choose({ y: season.year, r: round.slug, s: e.target.value })}>
          {round.sessions.map((s) => <option key={s.slug} value={s.slug}>{s.label}</option>)}
        </select>
        <a className="mut" href={`/${season.year}/${round.slug}/${session.slug}/`}>Session results →</a>
      </div>
      {!ready ? <p className="mut">Loading…</p>
        : "error" in ready ? <p className="mut">This session&apos;s data could not be loaded.</p>
        : ready.drivers.length < 2 ? <p className="mut">Not enough lap telemetry in this session for a replay.</p>
        : <Replay key={path} dataPath={path} title={ready.title} drivers={ready.drivers}
            defaults={[ready.drivers[0].code, ready.drivers[1].code]}
            corners={ready.summary.circuit.corners} rotation={ready.summary.circuit.rotation} />}
    </>
  );
}
