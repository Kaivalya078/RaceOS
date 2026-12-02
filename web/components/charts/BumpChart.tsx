import type { ResultRow } from "@/lib/data";

const W = 1100, H = 420, L = 34, R = 980, T = 12, B = 394;

/** Running order lap by lap. Hover a line to isolate it (CSS only); the team's second driver is dashed. */
export default function BumpChart({ positions, results }: { positions: Record<string, [number, number][]>; results: ResultRow[] }) {
  const laps = Math.max(...Object.values(positions).flatMap((p) => p.map((q) => q[0])));
  const n = Math.max(results.length, ...Object.values(positions).flatMap((p) => p.map((q) => q[1])));
  if (laps < 2 || n < 2) return null;
  const x = (i: number) => L + (i * (R - L)) / (laps - 1);
  const y = (p: number) => T + ((p - 1) * (B - T)) / (n - 1);

  const seenTeam = new Set<string>();
  const order = [...results].sort((a, b) => (a.pos ?? 99) - (b.pos ?? 99));
  const lines = order.filter((r) => positions[r.code]).map((r) => {
    const second = seenTeam.has(r.team ?? r.code);
    seenTeam.add(r.team ?? r.code);
    return { r, second, top: (r.pos ?? 99) <= 10, pts: positions[r.code] };
  });
  const ticks = [1, ...Array.from({ length: Math.floor(laps / 10) }, (_, i) => (i + 1) * 10).filter((t) => t < laps - 3), laps];

  return (
    <div className="scroll-x"><svg className="bump" viewBox={`0 0 ${W} ${H + 24}`} role="img" aria-label="Running order by lap">
      {ticks.map((t) => (
        <g key={t}>
          <line x1={x(t - 1)} x2={x(t - 1)} y1={T} y2={B} className="gl" />
          <text x={x(t - 1)} y={B + 20} className="ax">{t}</text>
        </g>
      ))}
      {[1, 5, 10, 15, 20].filter((p) => p <= n).map((p) => (
        <text key={p} x={L - 8} y={y(p) + 4} className="ax" textAnchor="end">{p}</text>
      ))}
      {[...lines].reverse().map(({ r, second, top, pts }) => (
        <polyline key={r.code} className={top ? "bl top" : "bl"} stroke={r.color ?? "#8b8f94"}
          strokeDasharray={second ? "6 4" : undefined}
          points={pts.map(([lap, p]) => `${x(lap - 1).toFixed(1)},${y(p).toFixed(1)}`).join(" ")}>
          <title>{r.name ?? r.code}</title>
        </polyline>
      ))}
      {lines.filter((l) => l.r.pos != null).map(({ r, top }) => (
        <text key={r.code} x={R + 8} y={y(r.pos!) + 4} className={top ? "bt top" : "bt"} fill={top ? (r.color ?? "#e8e4da") : "#8b8f94"}>
          {r.pos} {r.code}
        </text>
      ))}
    </svg></div>
  );
}
