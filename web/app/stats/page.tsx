import Leaderboard from "@/components/Leaderboard";
import { pageMeta } from "@/lib/data";

export const metadata = pageMeta("Formula 1 leaderboards by era – RaceOS",
  "Rank every Formula 1 driver or team by wins, poles, podiums, points or win rate, for any range of seasons.");

export default function StatsPage() {
  return (
    <main className="wrap" data-section="stats">
      <div className="hero hero-text"><div>
        <div className="crumb">Stats <b>/ Leaderboards</b> / pick an era</div>
        <h1>Leaderboards</h1>
        <p className="lede">Rank drivers or teams for any run of seasons. Click a column to rank by it.</p>
      </div></div>
      <Leaderboard />
    </main>
  );
}
