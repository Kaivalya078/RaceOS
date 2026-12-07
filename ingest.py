"""Ingest one race weekend (all finished sessions) into Postgres.

Usage: python ingest.py <year> <round> [session_slug] [--force] [--laps-only]
  python ingest.py 2025 24            # every finished session of the 2025 Abu Dhabi weekend
  python ingest.py 2025 24 race --force
"""
import sys

from app.ingestion.fastf1_loader import AUTH_MESSAGE, AuthExpired, ingest_weekend, token_ok


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) < 2:
        print(__doc__)
        return 1
    if not token_ok():
        print(AUTH_MESSAGE)
        return 2
    try:
        ingest_weekend(int(args[0]), int(args[1]), force="--force" in sys.argv, only=args[2] if len(args) > 2 else None,
                      laps_only="--laps-only" in sys.argv)
    except AuthExpired:
        print(AUTH_MESSAGE)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
