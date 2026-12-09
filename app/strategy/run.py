"""Export step: data/strategy/whatif.json and field_results.json -> site JSON. Never simulates.

Strategy is optional on the site: with no whatif.json this warns and writes nothing."""
import json
from pathlib import Path

WHATIF = Path("data/strategy/whatif.json")
FIELD = Path("data/strategy/field_results.json")
COUNTS = ("phase_a", "mh", "top3_fixed", "mode")


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


def _verdict(field: Path) -> dict | None:
    """The plan-choice back-test summed over its races: counts of hits and mean log-probabilities."""
    if not field.exists():
        return None
    data = json.loads(field.read_text(encoding="utf-8"))
    races = data["races"]
    n = max(len(races), 1)
    return {"n": len(races), "eta": data.get("eta"),
            "sim": {"top1": sum(r["top1"] for r in races), "top3": sum(r["top3"] for r in races),
                    "logp": sum(r["logp"] for r in races) / n},
            **{k: sum(r[k] for r in races) for k in COUNTS},
            "hist_logp": sum(r["hist_logp"] for r in races) / n}


def export_strategy(out: Path, by_race: dict, whatif: Path = WHATIF, field: Path = FIELD) -> int:
    """Writes out/whatif/<year>/<slug>.json per race and out/strategy.json; returns the races written."""
    if not whatif.exists():
        print("  strategy: no what-if results; run python -m app.strategy.whatif (skipping)")
        return 0
    index, tot = [], {"sim": 0.0, "grid": 0.0, "alone": 0.0, "n": 0}
    for r in json.loads(whatif.read_text(encoding="utf-8"))["races"]:
        ref = by_race.get(r["race_id"])
        if not ref:
            continue
        page = {"race": {k: ref[k] for k in ("year", "slug", "name")},
                **{k: r[k] for k in ("laps", "sc_laps", "vsc_laps", "replay", "drivers")}}
        _write(out / "whatif" / str(ref["year"]) / f"{ref['slug']}.json", page)
        index.append({"year": ref["year"], "round": ref["round"], "slug": ref["slug"], "name": ref["name"],
                      "sim_error": r["replay"]["sim"]})
        n = r["replay"]["n"]
        if n and all(r["replay"][k] is not None for k in ("sim", "grid", "alone")):
            for k in ("sim", "grid", "alone"):
                tot[k] += r["replay"][k] * n
            tot["n"] += n
    n = max(tot["n"], 1)
    replay = {k: round(tot[k] / n, 3) for k in ("sim", "grid", "alone")} | {"n": tot["n"]}
    _write(out / "strategy.json", {"races": sorted(index, key=lambda x: (x["year"], x["round"])), "replay": replay,
                                   "verdict": _verdict(field)})
    print(f"  strategy: {len(index)} races")
    return len(index)
