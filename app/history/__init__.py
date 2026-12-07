"""Historical data (F1DB)."""

F1DB_VERSION = "v2026.23.0"
# SHA-256 of each release's f1db-sql-postgresql.zip, checked in so a tampered release is refused. Bumping
# F1DB_VERSION means adding its hash here (from the release's checksums_sha256.txt, compared with the zip you got).
F1DB_SHA256 = {
    "v2026.22.0": "e6a9cdbf78bea97e764e130ba11f8c37538d2e752ebdd7d03bc498ddb471c690",
    "v2026.23.0": "d79b5546eca699b879c02b47d5d42e0d62caf075fff89fdd59aae65e35fd01a2",
}
