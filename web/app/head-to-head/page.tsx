import HeadToHead from "@/components/HeadToHead";
import { pageMeta } from "@/lib/data";

export const metadata = pageMeta("Head to head: compare two Formula 1 drivers – RaceOS",
  "Any two Formula 1 drivers side by side: titles, wins, poles, and who beat whom when they raced each other.");

export default function HeadToHeadPage() {
  return (
    <main className="wrap" data-section="h2h">
      <div className="hero hero-text"><div>
        <div className="crumb">Stats <b>/ Head to head</b></div>
        <h1>Head to head</h1>
        <p className="lede">Pick two drivers. Finishing ahead: a classified finish beats a retirement. Qualifying uses the
          official qualifying position. Grands Prix only.</p>
      </div></div>
      <HeadToHead />
    </main>
  );
}
