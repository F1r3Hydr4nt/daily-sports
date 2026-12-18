"""Attach the day's special-venue research (written by Claude from web search) to fixtures.
Usage: python3 -m collect.venues fixtures.json venues/YYYY-MM-DD.json
The file maps "<home> v <away>" -> {"venue", "city", "country", "note", "sources": [urls]} for every game that is NOT at the
home side's normal ground (international series, neutral sites, relocated games). Games with nothing to report are left out."""
import json
import sys

from collect.football import same_team

MAX = 300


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


def _clean(r):
    if not isinstance(r, dict):
        return None
    out = {k: " ".join(str(r.get(k) or "").split())[:MAX] for k in ("venue", "city", "country", "note")}
    out = {k: v for k, v in out.items() if v}
    if not (out.get("venue") or out.get("city")):
        return None
    out["sources"] = [u for u in (r.get("sources") or []) if isinstance(u, str) and u.startswith("http")][:4]
    return out


def apply(fixtures: list, research: dict) -> int:
    n = 0
    for f in fixtures:
        r = _clean(_find(research, f))
        if r:
            f["venue_note"] = r
            n += 1
    return n


def listing(fixtures: list) -> list:
    """Every modelled fixture already known to be special (ESPN flag, abroad, label rule or research), for the daily review."""
    from src.venue import special
    return [f"{f['home']} v {f['away']} [{s['kind']}: {s['detail']}]" for f in fixtures if f.get("models") and (s := special(f))]


if __name__ == "__main__":
    path, rpath = sys.argv[1], sys.argv[2]
    data = json.load(open(path))
    n = apply(data["fixtures"], json.load(open(rpath)))
    json.dump(data, open(path, "w"), indent=1)
    known = listing(data["fixtures"])
    print(f"special-venue research attached to {n} games; {len(known)} modelled games marked special" + (": " + "; ".join(known) if known else ""))
