"""Games not held at the home side's normal ground (neutral site, played abroad, one-off finals) must be marked special."""
import json
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from collect import espn, venues
from src import venue
from src.build import build

W = (datetime(2026, 12, 16, 9, tzinfo=timezone.utc), datetime(2026, 12, 17, 9, tzinfo=timezone.utc))
NOW = datetime(2026, 12, 16, 9, 0, tzinfo=ZoneInfo("Europe/Dublin"))


def _event(venue_obj=None, neutral=False, **extra):
    e = {"id": "1", "date": "2026-12-16T20:00Z", "status": {"state": "pre"}, "completed": False, "neutralSite": neutral,
         "competitors": [{"isHome": True, "displayName": "Ottawa Senators"}, {"isHome": False, "displayName": "Chicago Blackhawks"}]}
    if venue_obj:
        e["venue"] = venue_obj
    e.update(extra)
    return {"20261216": [e]}


# ---- collection: ESPN's own venue + neutralSite fields -------------------------------------------------------------

def test_espn_event_carries_venue_and_neutral_flag():
    ev = _event({"fullName": "Uber Arena", "address": {"city": "Berlin", "country": "Germany"}}, neutral=True)
    f = espn.team_events({"events": ev}, "nhl", "NHL", "u", W)[0]
    assert f["venue"] == {"name": "Uber Arena", "city": "Berlin", "country": "Germany"}
    assert f["neutral"] is True


def test_ordinary_home_game_has_no_neutral_flag_but_keeps_venue():
    ev = _event({"fullName": "Canadian Tire Centre", "address": {"city": "Ottawa", "country": "Canada"}})
    f = espn.team_events({"events": ev}, "nhl", "NHL", "u", W)[0]
    assert not f.get("neutral") and f["venue"]["city"] == "Ottawa"


def test_event_without_venue_is_fine():
    f = espn.team_events({"events": _event()}, "nhl", "NHL", "u", W)[0]
    assert "venue" not in f and not f.get("neutral")


# ---- classification -------------------------------------------------------------------------------------------------

def test_neutral_site_flag_is_special():
    s = venue.special({"sport": "ncaa", "neutral": True, "venue": {"name": "Cramton Bowl", "city": "Montgomery", "country": "USA"}})
    assert s["kind"] == "neutral" and "Cramton Bowl" in s["detail"]


def test_us_league_game_abroad_is_special_even_without_the_neutral_flag():
    s = venue.special({"sport": "nhl", "venue": {"name": "Uber Arena", "city": "Berlin", "country": "Germany"}})
    assert s["kind"] == "abroad" and "Berlin" in s["detail"] and "Germany" in s["detail"]


def test_us_and_canadian_venues_are_not_abroad():
    for c in ("USA", "Canada", "United States"):
        assert venue.special({"sport": "nhl", "venue": {"name": "Rink", "city": "X", "country": c}}) is None
    assert venue.special({"sport": "nba", "venue": {"name": "Arena", "city": "X"}}) is None  # no country: say nothing


def test_football_super_cups_and_finals_are_flagged_by_name_only_as_inferred():
    for comp in ("Supercopa de Espana", "UEFA Super Cup", "FA Community Shield", "Trophee des Champions", "FIFA Club World Cup",
                 "Copa del Rey Final", "FA Cup Final", "UEFA Champions League Final"):
        s = venue.special({"sport": "football", "competition": comp})
        assert s and s["kind"] == "label", comp
    for comp in ("Premier League", "Copa del Rey Semi-Final", "Carabao Cup Quarter-Final", "UEFA Champions League League Phase",
                 "MLS\xa0Cup Final", "Liga MX Final", "NWSL Championship Final", "Play-offs Final"):
        assert venue.special({"sport": "football", "competition": comp}) is None, comp


def test_researched_venue_note_wins_and_is_always_special():
    f = {"sport": "football", "competition": "Premier League", "neutral": False,
         "venue_note": {"venue": "Wembley", "city": "London", "country": "England", "note": "Moved from Anfield.", "sources": ["https://x.example/"]}}
    s = venue.special(f)
    assert s["kind"] == "researched" and "Wembley" in s["detail"] and "Moved from Anfield." in s["detail"]


# ---- researched venues file ------------------------------------------------------------------------------------------

RESEARCH = {"Ottawa Senators v Chicago Blackhawks": {"venue": "Uber Arena", "city": "Berlin", "country": "Germany",
                                                     "note": "NHL Global Series", "sources": ["https://www.nhl.com/x", "javascript:no"]}}


def test_venues_file_is_applied_by_team_names_and_sources_are_filtered():
    fx = [{"sport": "nhl", "home": "Ottawa Senators", "away": "Chicago Blackhawks"}, {"sport": "nhl", "home": "A", "away": "B"}]
    assert venues.apply(fx, RESEARCH) == 1
    assert fx[0]["venue_note"]["city"] == "Berlin" and fx[0]["venue_note"]["sources"] == ["https://www.nhl.com/x"]
    assert "venue_note" not in fx[1]


def test_venues_file_entry_needs_a_venue_or_city():
    fx = [{"sport": "nhl", "home": "Ottawa Senators", "away": "Chicago Blackhawks"}]
    assert venues.apply(fx, {"Ottawa Senators v Chicago Blackhawks": {"note": "x"}}) == 0


# ---- the page ---------------------------------------------------------------------------------------------------------

def _page(tmp_path, fx):
    base = {"sport": "nhl", "competition": "NHL", "kickoff": "2026-12-16T20:00:00+00:00", "status": "scheduled", "sources": []}
    m = {"name": "Odds Shark", "kind": "ai-model", "source": "covers.com", "url": "https://x/",
         "fetched_at": "2026-12-16T08:00:00+00:00", "score": {"home": 2.0, "away": 3.5}}
    p = tmp_path / "f.json"
    p.write_text(json.dumps({"fixtures": [{**base, "models": [m], **f} for f in fx], "skipped": []}))
    out = tmp_path / "i.html"
    assert build(str(p), str(out), NOW)["ok"]
    return out.read_text()


def test_page_shows_a_visible_special_venue_badge_for_a_game_abroad(tmp_path):
    html = _page(tmp_path, [{"home": "Ottawa Senators", "away": "Chicago Blackhawks",
                             "venue": {"name": "Uber Arena", "city": "Berlin", "country": "Germany"}}])
    assert 'class="venuebadge"' in html
    assert "Special venue" in html and "Played abroad" in html and "Uber Arena, Berlin, Germany" in html


def test_ordinary_game_has_no_badge(tmp_path):
    html = _page(tmp_path, [{"home": "Ottawa Senators", "away": "Chicago Blackhawks",
                             "venue": {"name": "Canadian Tire Centre", "city": "Ottawa", "country": "Canada"}}])
    assert 'class="venuebadge"' not in html


def test_label_inferred_badge_says_it_is_inferred(tmp_path):
    html = _page(tmp_path, [{"sport": "football", "competition": "Supercopa de Espana", "home": "Barcelona", "away": "Real Madrid",
                             "models": [{"name": "Predicd", "kind": "statistical-model", "source": "predicd.com", "url": "https://x/",
                                         "fetched_at": "2026-12-16T08:00:00+00:00", "probs": {"home": 50, "draw": 25, "away": 25}}]}])
    assert 'class="venuebadge"' in html and "inferred from the competition name" in html


def test_layout_stamp_is_v12(tmp_path):
    html = _page(tmp_path, [{"home": "A", "away": "B"}])
    assert "Layout v16" in html and "special-venue" in html
