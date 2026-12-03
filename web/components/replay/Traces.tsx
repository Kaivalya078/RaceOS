import type { MouseEvent, Ref } from "react";

/** Speed and delta traces; clicking seeks. Replay draws into the canvas. */
export default function Traces({ ref, onSeek }: { ref: Ref<HTMLCanvasElement>; onSeek: (e: MouseEvent<HTMLCanvasElement>) => void }) {
  return (
    <canvas ref={ref} className="rp-traces" onClick={onSeek} role="img"
      aria-label="Speed of both drivers and the time gap between them over the lap. Click to jump to that point." />
  );
}
