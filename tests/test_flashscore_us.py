import json
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from collect import flashscore as fs
from collect.run import attach_flashscore_us
from collect.synopses import apply_synopses
from src.build import build

AT = datetime(2026, 12, 30, 13, 0, tzinfo=timezone.utc)
KO = datetime(2026, 12, 31, 0, 0, tzinfo=timezone.utc)

PAGE = ('<article><div id="eventPreview"><p>Intro about the game.</p>'
        '<h2>Key Players</h2><p>Zion Williamson has the highest scoring average at 22.3 points per game.</p>'
        '<h2>Injury Report</h2><p>The Detroit Pistons list Cade Cunningham with a knee injury.</p>'
        '<h2>Betting Insights</h2><p>The average was 231.6 combined points; the bookmakers offered 54% implied.</p></div></article>')


def fx(sport="nba", home="Detroit Pistons", away="New Orleans Pelicans", models=True):
    return {"sport": sport, "competition": sport.upper(), "home": home, "away": away, "status": "scheduled", "kickoff": KO,
            "sources": [], **({"models": [{"name": "Dimers", "kind": "statistical-model", "source": "dimers.com", "url": "https://x/", "fetched_at": "2026-12-30T08:00:00+00:00", "probs": {"home": 60, "away": 40}}]} if models else {})}


def feed(home="Detroit Pistons", away="New Orleans Pelicans", ko=KO, comp="USA: NBA"):
    return [{"id": "rHft2dgt", "home": home, "away": away, "competition": comp, "kickoff": ko}]


def test_us_feed_ids_and_labels():
    assert fs.US_FEEDS["nba"] == (3, "USA: NBA") and fs.US_FEEDS["nhl"][0] == 4 and fs.US_FEEDS["nfl"][0] == 5
    assert fs.US_FEED_URL.format(sport_id=3, day=1).endswith("/f_3_1_0_en_1")


def test_us_preview_drops_betting_sections():
    pv = fs.us_preview(fs.parse_preview(PAGE))
    assert set(pv["sections"]) == {"Key Players", "Injury Report"}
    assert "231.6" not in json.dumps(pv) and "bookmakers" not in json.dumps(pv)


def test_attach_matches_exact_names_and_stores_no_pick_or_betting_text():
    f = fx()
    stats, raw = attach_flashscore_us([f], {"nba": feed()}, lambda u: (200, PAGE), "t")
    assert stats == {"nba": {"matched": 1, "previews": 1}}
    assert f["preview"]["match_id"] == "rHft2dgt" and "pick" not in f["preview"]
    assert "Injury Report" in raw["rHft2dgt"]["sections"] and "Betting Insights" not in raw["rHft2dgt"]["sections"]
    assert raw["rHft2dgt"]["sport"] == "nba"


def test_attach_skips_unmodelled_other_team_or_far_kickoff():
    f1, f2, f3 = fx(models=False), fx(home="Boston Celtics"), fx()
    attach_flashscore_us([f1, f2], {"nba": feed()}, lambda u: (200, PAGE), "t")
    assert "preview" not in f1 and "preview" not in f2
    attach_flashscore_us([f3], {"nba": feed(ko=KO + timedelta(hours=2))}, lambda u: (200, PAGE), "t")
    assert "preview" not in f3


def test_attach_counts_match_without_preview_page():
    f = fx()
    stats, raw = attach_flashscore_us([f], {"nba": feed()}, lambda u: (200, "<html>no preview</html>"), "t")
    assert stats == {"nba": {"matched": 1, "previews": 0}} and raw == {} and "preview" not in f


def test_synopses_keep_absences_and_render_without_pick_line(tmp_path):
    f = fx()
    attach_flashscore_us([f], {"nba": feed()}, lambda u: (200, PAGE), "t")
    n = apply_synopses([f], {"rHft2dgt": {"synopsis": "Home side favoured.", "absences": {"home": "Cade Cunningham out (knee).", "away": ""}}})
    assert n == 1 and f["preview"]["absences"] == {"home": "Cade Cunningham out (knee)."}
    f["kickoff"] = KO.isoformat()
    p = tmp_path / "f.json"
    p.write_text(json.dumps({"fixtures": [f], "skipped": []}))
    out = tmp_path / "i.html"
    assert build(str(p), str(out), datetime(2026, 12, 30, 14, 0, tzinfo=ZoneInfo("Europe/Dublin")))["ok"]
    html = out.read_text()
    assert "Cade Cunningham out (knee)." in html and "Absences" in html
    assert "no market named" not in html
