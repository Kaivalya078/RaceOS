import { getSeasons } from "@/lib/history";

const History = ({ latest }: { latest: number | undefined }) => (
  <>
    <a href="/" data-s="live">Live</a>
    <a href={`/${latest}/`} data-s="season">Season</a>
    <a href="/hopium/" data-s="hopium">Hopium</a>
    <a href="/compare/" data-s="compare">Compare laps</a>
    <div className="group">History</div>
    <a href="/drivers/" data-s="drivers">Drivers</a>
    <a href="/constructors/" data-s="constructors">Constructors</a>
    <a href="/circuits/" data-s="circuits">Circuits</a>
    <a href={`/${latest}/#seasons`} data-s="seasons">All seasons</a>
  </>
);

/** Left sidebar on wide screens; a top bar with a Menu on phones. The current item is marked by CSS from
 *  <main data-section="…">. */
export default function SideNav() {
  const latest = getSeasons().at(-1)?.year;
  return (
    <aside className="side">
      <a className="mark" href="/">RACEOS</a>
      <nav className="sidenav" aria-label="Main"><History latest={latest} /></nav>
      <details className="menu">
        <summary>Menu</summary>
        <nav aria-label="Main"><History latest={latest} /></nav>
      </details>
    </aside>
  );
}
