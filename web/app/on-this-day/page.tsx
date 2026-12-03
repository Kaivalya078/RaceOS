import OnThisDay from "@/components/OnThisDay";
import { pageMeta } from "@/lib/data";

export const metadata = pageMeta("On this day in Formula 1 – RaceOS",
  "Races, first wins, title deciders and drivers' birthdays on any day of the year since 1950.");

export default function OnThisDayPage() {
  return (
    <main className="wrap" data-section="onthisday">
      <div className="hero hero-text"><div>
        <div className="crumb">Stats <b>/ On this day</b></div>
        <h1>On this day</h1>
      </div></div>
      <section><OnThisDay /></section>
    </main>
  );
}
