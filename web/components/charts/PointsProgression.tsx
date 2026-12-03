import { nameOf, type HSeason } from "@/lib/history";
import { seriesColour } from "@/lib/teams";

const W = 1100, H = 380, L = 44, R = 930, T = 12, B = 354;

/** End labels pushed apart so none overlap (input is already in standings order, so y only grows). */
function labelYs(ys: number[], gap = 14): number[] {
  const out: number[] = [];
  ys.forEach((v, i) => out.push(i && v < out[i - 1] + gap ? out[i - 1] + gap : v));
  return out;
}

/** Cumulative points of the season's top ten, round by round. Hover a line to isolate it (CSS only). */
export default function PointsProgression({ season }: { season: HSeason }) {
  const rounds = season.calendar.filter((r) => r.run).length;
  const top = season.drivers.slice(0, 10).filter((d) => d.by_round.some((v) => v != null));
  if (rounds < 2 || top.length < 2) return null;
  const max = Math.max(...top.flatMap((d) => d.by_round.map((v) => v ?? 0)));
  const x = (i: number) => L + (i * (R - L)) / (rounds - 1);
  const y = (p: number) => B - (p * (B - T)) / (max || 1);
  const nth = top.map((d, i) => top.slice(0, i).filter((o) => o.team === d.team).length);
  const colour = top.map((d, i) => seriesColour(d.team, nth[i]));
  const step = max > 300 ? 100 : max > 60 ? 25 : 5;
  const grid = Array.from({ length: Math.floor(max / step) + 1 }, (_, i) => i * step);

  return (
    <div className="scroll-x"><svg className="bump pp" viewBox={`0 0 ${W} ${H + 24}`} role="img" aria-label="Championship points by round">
      {grid.map((g) => (
        <g key={g}>
          <line x1={L} x2={R} y1={y(g)} y2={y(g)} className="gl" />
          <text x={L - 8} y={y(g) + 4} className="ax" textAnchor="end">{g}</text>
        </g>
      ))}
      {season.calendar.slice(0, rounds).map((r, i) => (
        <text key={r.round} x={x(i)} y={B + 20} className="ax">{r.round}</text>
      ))}
      {[...top].reverse().map((d) => {
        const i = top.indexOf(d);
        let last = 0;
        const pts = d.by_round.slice(0, rounds).map((v, k) => { last = v ?? last; return `${x(k).toFixed(1)},${y(last).toFixed(1)}`; });
        return (
          <polyline key={d.driver} className={i < 3 ? "bl top" : "bl"} stroke={colour[i]} strokeDasharray={nth[i] ? "6 4" : undefined} points={pts.join(" ")}>
            <title>{nameOf(d.driver)}</title>
          </polyline>
        );
      })}
      {labelYs(top.map((d) => y(d.pts))).map((ly, i) => (
        <text key={top[i].driver} x={R + 8} y={ly + 4} className={i < 3 ? "bt top" : "bt"}
          fill={colour[i]}>
          {i + 1} {nameOf(top[i].driver).split(" ").pop()} {top[i].pts}
        </text>
      ))}
    </svg></div>
  );
}
