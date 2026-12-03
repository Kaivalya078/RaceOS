import { getSeasons } from "@/lib/history";

/** Grouped top menu; 2b sections join here as groups when they exist. */
export default function SiteHeader() {
  const latest = getSeasons().at(-1)?.year;
  return (
    <header className="top">
      <div className="wrap">
        <a className="mark" href="/">RACEOS</a>
        <nav className="nav" aria-label="Main">
          <a href={`/${latest}/`}>Seasons</a>
          <a href="/">Races</a>
          <a href="/drivers/">Drivers</a>
          <a href="/constructors/">Constructors</a>
          <a href="/circuits/">Circuits</a>
        </nav>
      </div>
    </header>
  );
}
