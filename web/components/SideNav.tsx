import { getSeasons, getStrategyIndex } from "@/lib/history";

const History = ({ latest, strategy }: { latest: number | undefined; strategy: boolean }) => (
  <>
    <a href="/" data-s="live">Live</a>
    <a href={`/${latest}/`} data-s="season">Season</a>
    <a href="/hopium/" data-s="hopium">Hopium</a>
    <a href="/compare/" data-s="compare">Compare laps</a>
    <a href="/predictor/" data-s="predictor">Predictor</a>
    {strategy && <a href="/strategy/" data-s="strategy">Strategy lab</a>}
    <div className="group">History</div>
    <a href="/drivers/" data-s="drivers">Drivers</a>
    <a href="/constructors/" data-s="constructors">Constructors</a>
    <a href="/circuits/" data-s="circuits">Circuits</a>
    <a href="/engines/" data-s="engines">Engines</a>
    <a href={`/${latest}/#seasons`} data-s="seasons">All seasons</a>
    <div className="group">Stats</div>
    <a href="/records/" data-s="records">Records</a>
    <a href="/stats/" data-s="stats">Leaderboards</a>
    <a href="/trends/" data-s="trends">Trends</a>
    <a href="/nations/" data-s="nations">Nations</a>
    <a href="/on-this-day/" data-s="onthisday">On this day</a>
    <a href="/head-to-head/" data-s="h2h">Head to head</a>
    <a href="/teammate-path/" data-s="path">Teammate path</a>
    <a href="/compare-circuits/" data-s="ccompare">Compare circuits</a>
  </>
);

/** Left sidebar on wide screens; a top bar with a Menu on phones. The current item is marked by CSS from
 *  <main data-section="…">. */
export default function SideNav() {
  const latest = getSeasons().at(-1)?.year;
  const strategy = getStrategyIndex() !== null;
  return (
    <aside className="side">
      <a className="mark" href="/">RACEOS</a>
      <nav className="sidenav" aria-label="Main"><History latest={latest} strategy={strategy} /></nav>
      <details className="menu">
        <summary>Menu</summary>
        <nav aria-label="Main"><History latest={latest} strategy={strategy} /></nav>
      </details>
    </aside>
  );
}
