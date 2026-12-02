import type { Ref } from "react";

/** Minimap canvas; Replay draws into it every frame. */
export default function MiniMap({ ref, a, b }: { ref: Ref<HTMLCanvasElement>; a: { code: string; color: string }; b: { code: string; color: string } }) {
  return (
    <div className="rp-panel rp-mini">
      <canvas ref={ref} role="img" aria-label={`Track map coloured by who was faster in each of 25 mini-sectors, ${a.code} or ${b.code}`} />
      <div className="rp-legend">
        <span>Faster</span>
        {[a, b].map((d) => <span key={d.code}><i style={{ background: d.color }} />{d.code}</span>)}
      </div>
    </div>
  );
}
