import type { Circuit } from "@/lib/data";

/** Track outline as an SVG line, rotated the way the official map is drawn. */
export default function CircuitOutline({ circuit, width = 360, height = 220 }: {
  circuit: Circuit; width?: number; height?: number;
}) {
  const { x, y } = circuit.outline;
  if (!x.length) return null;
  const a = (circuit.rotation * Math.PI) / 180;
  const pts = x.map((xi, i) => [xi * Math.cos(a) - y[i] * Math.sin(a), -(xi * Math.sin(a) + y[i] * Math.cos(a))]);
  const xs = pts.map((p) => p[0]);
  const ys = pts.map((p) => p[1]);
  const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys);
  const pad = 8;
  const k = Math.min((width - 2 * pad) / (maxX - minX), (height - 2 * pad) / (maxY - minY));
  const ox = (width - (maxX - minX) * k) / 2;
  const oy = (height - (maxY - minY) * k) / 2;
  const points = pts.map(([px, py]) => `${((px - minX) * k + ox).toFixed(1)},${((py - minY) * k + oy).toFixed(1)}`).join(" ");
  return (
    <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Circuit map">
      <polyline points={points} fill="none" stroke="var(--paint)" strokeWidth={3} strokeLinejoin="round" />
    </svg>
  );
}
