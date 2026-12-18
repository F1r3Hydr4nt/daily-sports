"""Games that are NOT held at the home side's normal ground (neutral site, played abroad, one-off finals).
The user wants these marked on the page (user request 2026-12-18, after an NHL game in Germany went unmarked).

Evidence, strongest first:
  researched  - Claude found it by web search for the day's games (`venues/YYYY-MM-DD.json`, collect/venues.py), with sources
  abroad      - a US-league game (NHL/NFL/NBA/WNBA/MLB/NCAA) whose ESPN venue country is not the USA or Canada
  neutral     - ESPN's own `neutralSite` flag
  label       - football only, INFERRED from the competition name (super cups, cup finals): usually a neutral ground, but the
                feeds publish no venue, so the badge says it is inferred
"""
import re

US_LEAGUES = {"nhl", "nfl", "nba", "wnba", "mlb", "ncaa"}
HOME_COUNTRIES = {"usa", "us", "u.s.", "u.s.a.", "united states", "united states of america", "canada", "can"}
# one-off, single-venue football matches. Finals are only matched for knockout CUP / continental / national-team competitions;
# league play-off finals (MLS Cup, NWSL, Liga MX, two-legged finals) are played at a club's own ground, so they are excluded.
SUPER = re.compile(r"super\s*cup|supercopa|supercoppa|supertaca|community shield|troph[ée]e des champions|club world cup|"
                   r"intercontinental cup|cup of nations", re.I)
FINAL = re.compile(r"(?<!semi-)(?<!semi )(?<!quarter-)(?<!quarter )(?<!1/2-)(?<!1/4-)(?<!1/8-)(?<!1/16-)(?<!1/32-)\bfinals?\b", re.I)


CUP_WORD = re.compile(r"cup|copa|coppa|pokal|coupe|ta[cç]a|beker|trophy|shield|champions league|europa league|conference league|"
                      r"nations league|euro\b|world cup|league cup", re.I)
NOT_NEUTRAL = re.compile(r"\bmls\b|nwsl|liga mx|play-?offs?|libertadores|sudamericana|\bleg\b|first leg|second leg|\bhome\b|\baway\b", re.I)


def _label_hint(comp: str) -> bool:
    comp = comp.replace("\xa0", " ")
    if NOT_NEUTRAL.search(comp):
        return False
    return bool(SUPER.search(comp) or (FINAL.search(comp) and CUP_WORD.search(comp)))


def _where(v: dict) -> str:
    return ", ".join(x for x in (v.get("name") or v.get("venue"), v.get("city"), v.get("country")) if x)


def special(f: dict):
    """None for an ordinary game, else {'kind', 'label', 'detail', 'sources'} describing why the venue is special."""
    note = f.get("venue_note")
    if isinstance(note, dict) and (note.get("venue") or note.get("city")):
        bits = [_where(note), note.get("note")]
        return {"kind": "researched", "label": "Not at the usual home ground", "detail": " - ".join(b for b in bits if b),
                "sources": note.get("sources") or []}
    v = f.get("venue") if isinstance(f.get("venue"), dict) else {}
    country = (v.get("country") or "").strip().lower()
    if f.get("sport") in US_LEAGUES and country and country not in HOME_COUNTRIES:
        return {"kind": "abroad", "label": "Played abroad", "detail": _where(v), "sources": []}
    if f.get("neutral") is True:
        return {"kind": "neutral", "label": "Neutral site", "detail": _where(v), "sources": []}
    comp = f.get("competition") or ""
    if f.get("sport") == "football" and _label_hint(comp):
        return {"kind": "label", "label": "Probably a neutral ground", "detail": "inferred from the competition name, check the venue",
                "sources": []}
    return None
