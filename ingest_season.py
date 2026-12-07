"""Ingest every finished session of a season, one weekend after another. Resumable.

Usage: python ingest_season.py <year> [--force] [--laps-only]
  --laps-only  laps + weather, no telemetry (training seasons, not shown on the site)
"""
import sys
import time

import fastf1

from app.ingestion.fastf1_loader import AUTH_MESSAGE, PAUSE_S, AuthExpired, _cache, ingest_weekend, token_ok


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__)
        return 1
    if not token_ok():
        print(AUTH_MESSAGE)
        return 2
    year = int(args[0])
    _cache()
    schedule = fastf1.get_event_schedule(year, include_testing=False)
    rounds = sorted(int(r) for r in schedule["RoundNumber"] if r > 0)
    for rnd in rounds:
        print(f"\n[{year} round {rnd}/{rounds[-1]}]")
        try:
            ingest_weekend(year, rnd, force="--force" in sys.argv, laps_only="--laps-only" in sys.argv)
        except AuthExpired:
            print(AUTH_MESSAGE)
            return 2
        time.sleep(PAUSE_S)
    return 0


if __name__ == "__main__":
    sys.exit(main())
