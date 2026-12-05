import json
from datetime import datetime
from zoneinfo import ZoneInfo

from collect import cupresearch
from src.build import build

NOW = datetime(2026, 12, 5, 9, 0, tzinfo=ZoneInfo("Europe/Dublin"))


def _page(tmp_path, fx):
    base = {"sport": "football", "kickoff": "2026-12-05T15:00:00+00:00", "status": "scheduled", "sources": []}
    m = {"name": "Predicd", "kind": "statistical-model", "source": "predicd.com", "url": "https://x/",
         "fetched_at": "2026-12-05T08:00:00+00:00", "probs": {"home": 70, "draw": 20, "away": 10}}
    p = tmp_path / "f.json"
    p.write_text(json.dumps({"fixtures": [{**base, "models": [m], **f} for f in fx], "skipped": []}))
    out = tmp_path / "i.html"
    assert build(str(p), str(out), NOW)["ok"]
    return out.read_text()


def test_league_position_sits_in_brackets_to_the_right_of_the_name(tmp_path):
    html = _page(tmp_path, [{"competition": "Premier League", "home": "Arsenal", "away": "Fulham",
                             "table": {"home": {"pos": 1, "league": "Premier League", "short": "PL", "labelled": False},
                                       "away": {"pos": 14, "league": "Premier League", "short": "PL", "labelled": False}}}])
    assert '<span class="pos" title="Premier League: 1st">(1)</span>' in html
    assert '(14)</span>' in html
    assert html.index("Arsenal") < html.index('(1)</span>') < html.index("Fulham")


def test_cup_game_shows_the_domestic_league_label_with_the_number(tmp_path):
    html = _page(tmp_path, [{"competition": "FA Cup", "home": "Wigan Athletic", "away": "Barnsley FC",
                             "table": {"home": {"pos": 18, "league": "League One", "short": "L1", "labelled": True}}}])
    assert '(L1 18)</span>' in html and 'title="League One: 18th"' in html


def test_no_table_no_brackets(tmp_path):
    html = _page(tmp_path, [{"competition": "Premier League", "home": "Arsenal", "away": "Fulham"}])
    assert 'class="pos"' not in html


RESEARCH = {"Wigan Athletic v Barnsley FC": {
    "home": {"strength": "full", "note": "Manager said he will pick his strongest side."},
    "away": {"strength": "rotated", "note": "Several changes expected with a league game on Tuesday."},
    "sources": ["https://example.com/preview"]}}


def test_apply_attaches_research_by_team_names_and_ignores_bad_values():
    fx = [{"sport": "football", "competition": "FA Cup", "home": "Wigan Athletic", "away": "Barnsley FC"},
          {"sport": "football", "competition": "FA Cup", "home": "A", "away": "B"}]
    assert cupresearch.apply(fx, RESEARCH) == 1
    assert fx[0]["cup_research"]["away"]["strength"] == "rotated" and "cup_research" not in fx[1]
    bad = {"A v B": {"home": {"strength": "bananas", "note": "x"}, "away": {"strength": "full", "note": ""}}}
    cupresearch.apply(fx, bad)
    assert "cup_research" not in fx[1]            # an unknown strength label is rejected, not guessed


def test_cup_research_facet_is_shown_with_labels_notes_and_sources(tmp_path):
    f = {"competition": "FA Cup", "home": "Wigan Athletic", "away": "Barnsley FC", "cup_research": RESEARCH["Wigan Athletic v Barnsley FC"]}
    html = _page(tmp_path, [f])
    assert "Near full strength" in html and "Weaker second string" in html
    assert "strongest side" in html and "https://example.com/preview" in html
    assert "line-ups" in html.lower()             # honest about what the research is


def test_cup_without_research_says_so(tmp_path):
    html = _page(tmp_path, [{"competition": "FA Cup", "home": "Wigan Athletic", "away": "Barnsley FC"}])
    assert "No squad-strength research" in html


def test_missing_research_lists_the_cup_games_without_it():
    fx = [{"sport": "football", "competition": "FA Cup", "home": "A", "away": "B", "models": [1]},
          {"sport": "football", "competition": "Premier League", "home": "C", "away": "D", "models": [1]}]
    assert cupresearch.missing(fx) == ["A v B"]
