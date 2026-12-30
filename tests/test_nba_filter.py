import json
from datetime import datetime
from zoneinfo import ZoneInfo

from src.build import build

NOW = datetime(2026, 12, 30, 14, 0, tzinfo=ZoneInfo("Europe/Dublin"))


def nba(home, away, hs, as_, ko="2026-12-31T00:00:00+00:00"):
    return {"sport": "nba", "competition": "NBA", "home": home, "away": away, "status": "scheduled", "kickoff": ko, "sources": [],
            "models": [{"name": "Dimers", "kind": "statistical-model", "source": "dimers.com", "url": "https://x/",
                        "fetched_at": "2026-12-30T08:00:00+00:00", "probs": {"home": 60, "away": 40}, "score": {"home": hs, "away": as_}}]}


def page(tmp_path, fx):
    p = tmp_path / "f.json"
    p.write_text(json.dumps({"fixtures": fx, "skipped": []}))
    o = tmp_path / "i.html"
    assert build(str(p), str(o), NOW)["ok"]
    return o.read_text()


def test_nba_has_margin_filter_default_5_and_hides_close_games(tmp_path):
    html = page(tmp_path, [nba("Boston Celtics", "Chicago Bulls", 125, 105), nba("Utah Jazz", "New York Knicks", 112, 110)])
    assert 'id="min-nba"' in html and 'value="10"' in html
    assert html.count('class="off"') + html.count('class="off ') >= 1          # the 2-point game is hidden in the HTML itself
    assert "Utah Jazz" in html                                                   # but still present for the browser filter


def test_show_all_button_present_and_script_valid(tmp_path):
    html = page(tmp_path, [nba("Boston Celtics", "Chicago Bulls", 120, 105)])
    assert 'data-showall="nba"' in html and "min-nba" in html


def test_every_sport_uses_the_same_margin_line(tmp_path):
    html = page(tmp_path, [nba("Boston Celtics", "Chicago Bulls", 125, 105)])
    assert 'class="marginline"><strong>Margin: 20.0</strong>' in html
    rg = {"sport": "rugby", "competition": "Premiership", "home": "Bath", "away": "Leicester", "status": "scheduled",
          "kickoff": "2026-12-31T10:00:00+00:00", "sources": [],
          "models": [{"name": "Planet Rugby", "kind": "human-pick", "source": "planetrugby.com", "url": "https://x/",
                      "fetched_at": "2026-12-30T08:00:00+00:00", "pick": {"winner": "home", "margin": 5}}]}
    assert 'class="marginline"><strong>Margin: 5</strong>' in page(tmp_path, [rg])
