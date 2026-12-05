"""Attach the day's cup-squad research (written by Claude from pre-match reporting) to cup fixtures.
Usage: python3 -m collect.cupresearch fixtures.json cups/YYYY-MM-DD.json
The research file maps "<home> v <away>" -> {"home": {"strength", "note"}, "away": {"strength", "note"}, "sources": [urls]}
where strength is full (near full strength), rotated (weaker / second string) or unclear."""
import json
import sys

from collect.football import same_team
from src.cups import is_cup

STRENGTHS = ("full", "rotated", "unclear")
MAX = 400


def _clean(side):
    if not isinstance(side, dict) or side.get("strength") not in STRENGTHS:
        return None
    note = " ".join(str(side.get("note") or "").split())[:MAX]
    return {"strength": side["strength"], "note": note}


def _find(research: dict, f: dict):
    key = f"{f['home']} v {f['away']}"
    if key in research:
        return research[key]
    for k, v in research.items():
        if " v " in k:
            h, a = k.split(" v ", 1)
            if same_team(h, f["home"]) and same_team(a, f["away"]):
                return v
    return None


def apply(fixtures: list, research: dict) -> int:
    n = 0
    for f in fixtures:
        if f.get("sport") != "football" or not is_cup(f.get("competition")):
            continue
        r = _find(research, f)
        home, away = (_clean(r.get(s)) for s in ("home", "away")) if isinstance(r, dict) else (None, None)
        if not (home and away):
            continue
        srcs = [u for u in (r.get("sources") or []) if isinstance(u, str) and u.startswith("http")][:4]
        f["cup_research"] = {"home": home, "away": away, "sources": srcs}
        n += 1
    return n


def missing(fixtures: list) -> list:
    """Modelled cup games that still have no research (the daily run must list these and research them)."""
    return [f"{f['home']} v {f['away']}" for f in fixtures
            if f.get("sport") == "football" and f.get("models") and is_cup(f.get("competition")) and not f.get("cup_research")]


if __name__ == "__main__":
    path, rpath = sys.argv[1], sys.argv[2]
    data = json.load(open(path))
    n = apply(data["fixtures"], json.load(open(rpath)))
    json.dump(data, open(path, "w"), indent=1)
    todo = missing(data["fixtures"])
    print(f"cup research attached to {n} games; {len(todo)} modelled cup games without it" + (": " + "; ".join(todo) if todo else ""))
