"""Domestic league-table positions for football teams, read from ESPN's standings pages (they embed the table as JSON
in window['__espnfitt__'], the same way the other ESPN pages do).  Used to show '(4)' beside a team name; for cup and
continental games the number is labelled with its league ('PL 4') because the game itself is not in that table."""
import json
import re

from collect.football import same_team, norm, _sim, _tokens
from src.cups import is_cup
from src.gender import is_female

URL = "https://www.espn.com/soccer/standings/_/league/{code}"
FITT = re.compile(r"window\['__espnfitt__'\]\s*=\s*(\{.*?\});</script>", re.S)
# ESPN league code -> (name, short label shown on cup/continental rows). Only leagues whose table ESPN keeps current.
LEAGUES = {
    "eng.1": ("Premier League", "PL"), "eng.2": ("Championship", "Champ"), "eng.3": ("League One", "L1"),
    "eng.4": ("League Two", "L2"), "eng.5": ("National League", "NL"), "sco.1": ("Scottish Premiership", "SPL"),
    "sco.2": ("Scottish Championship", "SChamp"), "ger.1": ("Bundesliga", "BL"), "ger.2": ("2. Bundesliga", "BL2"),
    "esp.1": ("La Liga", "LL"), "esp.2": ("La Liga 2", "LL2"), "ita.1": ("Serie A", "SA"), "ita.2": ("Serie B", "SB"),
    "fra.1": ("Ligue 1", "L1 FR"), "fra.2": ("Ligue 2", "L2 FR"), "ned.1": ("Eredivisie", "Ered"),
    "ned.2": ("Keuken Kampioen Divisie", "KKD"), "por.1": ("Primeira Liga", "PL PT"), "bel.1": ("Belgian Pro League", "BPL"),
    "tur.1": ("Super Lig", "SL"), "aut.1": ("Austrian Bundesliga", "ABL"), "gre.1": ("Greek Super League", "GSL"),
    "den.1": ("Danish Superliga", "DSL"), "swe.1": ("Allsvenskan", "Alls"), "nor.1": ("Eliteserien", "Elite"),
    "rus.1": ("Russian Premier League", "RPL"),
}
# Games between national teams: team names are countries, so a club table must never be consulted.
_INTERNATIONAL = ("nations league", "world cup", "euro", "friendl", "africa cup", "asian cup", "gold cup", "copa america",
                  "international", "qualif")
# Games that are not in the team's own domestic table: the number is shown with its league label.
_NOT_LEAGUE = ("champions league", "europa", "conference league", "libertadores", "sudamericana", "club world")


# Club names the other sources spell differently from ESPN (keys are collect.football.norm() of the other source's name).
ESPN_NAME = {"1 fc koln": "FC Cologne", "1 koln": "FC Cologne", "fc koln": "FC Cologne", "koln": "FC Cologne", "hearts": "Heart of Midlothian",
             "aarhus gf": "AGF", "inter": "Internazionale", "deportivo la coruna": "Deportivo",
             "real sociedad b": "Real Sociedad II", "paris saintgermain": "Paris Saint-Germain", "psg": "Paris Saint-Germain"}


def parse(page: str) -> list:
    """[(team name, position)] in table order, over every group on the page (split leagues give one list per group)."""
    m = FITT.search(page or "")
    if not m:
        return []
    try:
        groups = json.loads(m.group(1))["page"]["content"]["standings"]["groups"]["groups"]
    except (KeyError, TypeError, ValueError):
        return []
    return [(row["team"]["displayName"], i) for g in groups for i, row in enumerate(g.get("standings", []), 1)]


def collect_table(fetch, skipped: list) -> list:
    """Fetch every league in LEAGUES; a page that fails is noted under skipped and that league simply has no numbers."""
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(6) as ex:
        pages = list(ex.map(lambda c: fetch(URL.format(code=c)), LEAGUES))
    table, failed = [], []
    for code, (code_, body) in zip(LEAGUES, pages):
        name, short = LEAGUES[code]
        rows = parse(body) if code_ == 200 and body else []
        if not rows:
            failed.append(code)
        table += [{"team": t, "pos": p, "league": name, "short": short} for t, p in rows]
    skipped.append(f"espn.com soccer standings: {len(LEAGUES) - len(failed)} of {len(LEAGUES)} league tables read"
                   + (f"; no table for {', '.join(failed)}" if failed else ""))
    return table


# Words shared by many unrelated clubs: sharing only one of these ("Dover Athletic" / "Athletic Club") is not a match.
_GENERIC = {"athletic", "united", "city", "town", "county", "rovers", "wanderers", "albion", "real", "sporting", "dynamo",
            "rangers", "royal", "olympic", "racing", "st", "saint", "borussia", "eintracht", "sport", "union"}


def _same(a: str, b: str) -> bool:
    if not same_team(a, b):
        return False
    common = _tokens(a) & _tokens(b)
    return bool(common - _GENERIC) or _tokens(a) == _tokens(b)


def lookup(table: list, name: str):
    """The table entry for a club, or None when it is in no table we hold or the name is ambiguous."""
    name = ESPN_NAME.get(norm(name), name)
    hits = [e for e in table if _same(e["team"], name)]
    if len(hits) > 1:
        best = max(_sim(e["team"], name) for e in hits)
        hits = [e for e in hits if _sim(e["team"], name) == best]
    return hits[0] if len(hits) == 1 else None


def attach(fixtures: list, table: list) -> int:
    """Set fixture['table'] = {'home': {...}, 'away': {...}} for football games of clubs found in a table.
    Returns the number of fixtures that got at least one number."""
    n = 0
    for f in fixtures:
        comp = (f.get("competition") or "").lower()
        if f.get("sport") != "football" or is_female(f) or any(w in comp for w in _INTERNATIONAL):
            continue
        labelled = is_cup(comp) or any(w in comp for w in _NOT_LEAGUE)
        found = {}
        for side in ("home", "away"):
            e = lookup(table, f[side])
            if e:
                found[side] = {"pos": e["pos"], "league": e["league"], "short": e["short"], "labelled": labelled}
        if found:
            f["table"] = found
            n += 1
    return n
