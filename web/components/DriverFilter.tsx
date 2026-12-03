"use client";
import Flag from "@/components/Flag";
import TeamBadge, { Stripe } from "@/components/TeamBadge";
import { useMemo, useState } from "react";
import { matchDriver } from "@/lib/filter";
import type { HDriverRow } from "@/lib/history";

/** Search + decade + nationality over an A–Z table. Used for drivers and constructors (same row shape). */
export default function DriverFilter({ rows, base, noun }: { rows: HDriverRow[]; base: string; noun: string }) {
  const [q, setQ] = useState("");
  const [decade, setDecade] = useState<number | null>(null);
  const [nat, setNat] = useState<string | null>(null);
  const nats = useMemo(() => [...new Set(rows.map((r) => r.nat))].sort(), [rows]);
  const decades = useMemo(() => {
    const ys = rows.flatMap((r) => (r.from != null ? [r.from] : []));
    const out: number[] = [];
    for (let d = Math.floor(Math.min(...ys) / 10) * 10; d <= Math.max(...rows.map((r) => r.to ?? 0)); d += 10) out.push(d);
    return out;
  }, [rows]);
  const shown = rows.filter((r) => matchDriver(r, { q, decade, nat }));

  return (
    <section>
      <div className="filters">
        <input type="search" placeholder={`Search ${noun}`} aria-label={`Search ${noun}`} value={q} onChange={(e) => setQ(e.target.value)} />
        <select aria-label="Decade" value={decade ?? ""} onChange={(e) => setDecade(e.target.value ? Number(e.target.value) : null)}>
          <option value="">All decades</option>
          {decades.map((d) => <option key={d} value={d}>{d}s</option>)}
        </select>
        <select aria-label="Nationality" value={nat ?? ""} onChange={(e) => setNat(e.target.value || null)}>
          <option value="">All nationalities</option>
          {nats.map((n) => <option key={n} value={n}>{n}</option>)}
        </select>
        <span className="mut">{shown.length} of {rows.length}</span>
      </div>
      <div className="scroll-x"><table className="rounds">
        <thead><tr>{base === "constructors" && <th aria-hidden />}<th>Name</th><th className="hide-sm">Nationality</th><th className="n">Years</th><th className="n">Starts</th><th className="n">Wins</th><th className="n">Titles</th></tr></thead>
        <tbody>
          {shown.map((r) => (
            <tr key={r.id}>
              {base === "constructors" && <Stripe id={r.id} />}
              <td>{base === "constructors" ? <><TeamBadge id={r.id} name={r.name} /> </> : <Flag cc={r.cc} />}
                <a href={`/${base}/${r.id}/`}>{r.name}</a></td>
              <td className="hide-sm mut">{base === "constructors" && <Flag cc={r.cc} />}{r.nat}</td>
              <td className="n yrs">{r.from == null ? "" : r.from === r.to ? r.from : `${r.from}–${r.to}`}</td>
              <td className="n">{r.starts}</td>
              <td className="n">{r.wins || ""}</td>
              <td className="n">{r.titles || ""}</td>
            </tr>
          ))}
        </tbody>
      </table></div>
    </section>
  );
}
