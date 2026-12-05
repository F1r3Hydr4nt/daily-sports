"""League-table places for football teams, taken from Predicd's own page (it prints the league place beside each team
name, e.g. 'Arsenal FC (1.)', so no extra requests are needed).  Shown as '(4)' beside the team name.
League games use Predicd's number for their own league.  Predicd prints none for cup games, so a cup (or continental)
tie borrows each club's place from that club's league game elsewhere on the same page, labelled with its league
('L1 18') unless both clubs are in the same league, when the bare numbers are enough."""
import re

from collect.football import same_team, _tokens
from src.cups import is_cup
from src.gender import is_female

# Games between national teams: team names are countries, so no club place applies.
_INTERNATIONAL = ("nations league", "world cup", "euro", "friendl", "africa cup", "asian cup", "gold cup", "copa america",
                  "international", "qualif")
# Not the club's own league table: the place is looked up from its league game instead.
_NOT_LEAGUE = ("champions league", "europa", "conference league", "libertadores", "sudamericana", "club world")
SHORT = {"premier league": "PL", "efl championship": "Champ", "championship": "Champ", "league one": "L1", "league two": "L2",
         "national league": "NL", "premiership": "SPL", "1. bundesliga": "BL", "2. bundesliga": "BL2", "primera division": "LL",
         "segunda division": "LL2", "serie a": "SA", "serie b": "SB", "ligue 1": "L1 FR", "ligue 2": "L2 FR",
         "eredivisie": "Ered", "primeira liga": "PL PT", "jupiler pro league": "BPL", "super lig": "SL", "bundesliga": "BL"}
# Words shared by many unrelated clubs: sharing only one of these ("Dover Athletic" / "Athletic Club") is not a match.
_GENERIC = {"athletic", "united", "city", "town", "county", "rovers", "wanderers", "albion", "real", "sporting", "dynamo",
            "rangers", "royal", "olympic", "racing", "st", "saint", "borussia", "eintracht", "sport", "union"}


def _plain(s: str) -> str:
    return (s or "").lower().replace("é", "e").replace("ü", "u").replace("ö", "o").replace("ä", "a").replace("\xa0", " ")


def short_label(comp: str) -> str:
    c = _plain(comp)
    return SHORT.get(c) or (comp if len(comp) <= 8 else "".join(w[0] for w in re.findall(r"[A-Za-z0-9]+", comp)).upper())


def _same(a: str, b: str) -> bool:
    if not same_team(a, b):
        return False
    return bool((_tokens(a) & _tokens(b)) - _GENERIC) or _tokens(a) == _tokens(b)


def _kind(f) -> str:
    comp = _plain(f.get("competition"))
    if f.get("sport") != "football" or is_female(f) or any(w in comp for w in _INTERNATIONAL):
        return "skip"
    return "other" if is_cup(comp) or any(w in comp for w in _NOT_LEAGUE) else "league"


def attach(fixtures: list) -> int:
    """Set fixture['table'] = {'home': {pos, league, short, labelled}, 'away': {...}}; returns fixtures that got one."""
    known = []                      # (team, pos, league) from league games with a Predicd place
    for f in fixtures:
        if _kind(f) == "league" and f.get("positions"):
            for side in ("home", "away"):
                if f["positions"].get(side):
                    known.append((f[side], f["positions"][side], f["competition"]))

    def find(name):
        hits = [k for k in known if _same(k[0], name)]
        return hits[0] if len(hits) == 1 or (hits and len({(h[1], h[2]) for h in hits}) == 1) else None

    n = 0
    for f in fixtures:
        kind = _kind(f)
        found = {}
        if kind == "league" and f.get("positions"):
            for side, pos in f["positions"].items():
                if pos:
                    found[side] = {"pos": pos, "league": f["competition"], "short": short_label(f["competition"]), "labelled": False}
        elif kind == "other":
            for side in ("home", "away"):
                k = find(f[side])
                if k:
                    found[side] = {"pos": k[1], "league": k[2], "short": short_label(k[2]), "labelled": True}
            if len(found) == 2 and found["home"]["league"] == found["away"]["league"]:
                for v in found.values():
                    v["labelled"] = False      # both clubs share the league: the bare numbers are enough
        if found:
            f["table"] = found
            n += 1
    return n
