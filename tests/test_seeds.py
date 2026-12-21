from datetime import datetime, timezone

from collect import espn

STANDINGS = {"standings": {"groups": {"headers": {"playoffseed": {"i": 1}}, "groups": [
    {"name": "Eastern Conference", "children": [{"name": "Atlantic", "standings": [
        {"team": {"displayName": "Ottawa Senators"}, "stats": ["x", "3"]},
        {"team": {"displayName": "Buffalo Sabres"}, "stats": ["x", "-"]}]}]}]}}}


def test_playoff_seeds_read_by_header_index_and_skip_dashes():
    s = espn.playoff_seeds(STANDINGS)
    assert s["Ottawa Senators"]["pos"] == 3 and "Eastern Conference" in s["Ottawa Senators"]["league"]
    assert "Buffalo Sabres" not in s


def test_attach_seeds_only_for_sport():
    s = espn.playoff_seeds(STANDINGS)
    fx = [{"sport": "nhl", "home": "Ottawa Senators", "away": "Buffalo Sabres"}, {"sport": "nfl", "home": "Ottawa Senators", "away": "x"}]
    assert espn.attach_seeds(fx, s, "nhl") == 1
    assert fx[0]["table"] == {"home": s["Ottawa Senators"]} and "table" not in fx[1]


def test_tennis_seed_from_rnk():
    now = datetime(2026, 12, 15, 8, tzinfo=timezone.utc)
    content = {"scoreboard": {"tournaments": [], "competitions": {"1": {
        "date": "2026-12-15T13:00Z", "status": {"state": "pre"}, "competitors": [
            {"nm": "A Seed", "rnk": 6}, {"nm": "B Unseeded"}]}}}}
    out = espn.tennis(content, "u", (now, datetime(2026, 12, 16, tzinfo=timezone.utc)))
    assert out[0]["table"] == {"home": {"pos": 6, "league": "Tournament seed", "short": "seed", "labelled": True}}


def test_standings_missing_page_is_empty():
    assert espn.playoff_seeds(None) == {}


def test_setprob_ranks_become_world_ranking_table():
    from collect import run, setprob
    rows = [{"p1_name": "A One", "p2_name": "B Two", "predicted_winner": "A One", "confidence": 60, "p1_rank": 514, "p2_rank": None,
             "match_time": "2026-12-15T12:00:00+00:00"}]
    p = setprob.parse_api(rows)
    assert (p[0]["rank_a"], p[0]["rank_b"]) == (514, None)
    out = run.setprob_only_fixtures(p, [], (datetime(2026, 12, 15, 8, tzinfo=timezone.utc), datetime(2026, 12, 16, tzinfo=timezone.utc)), "t")
    assert out[0]["table"] == {"home": {"pos": 514, "league": "World ranking", "short": "WR", "labelled": True}}


def test_rank_wins_over_seed_but_seed_stays_in_tooltip():
    from collect import setprob
    t = setprob.rank_table(12, None, {"home": {"pos": 6, "league": "Tournament seed", "short": "seed", "labelled": True}})
    assert t["home"]["pos"] == 12 and "seed 6" in t["home"]["league"]


def test_ncaa_poll_rank_from_schedule_row():
    now = datetime(2026, 12, 21, 8, tzinfo=timezone.utc)
    ev = {"id": "1", "date": "2026-12-21T20:00Z", "status": {"state": "pre"}, "competitors": [
        {"displayName": "Illinois Fighting Illini", "isHome": True, "rank": 1},
        {"displayName": "Missouri Tigers", "isHome": False, "rank": 99}]}
    out = espn.team_events({"events": {"20261221": [ev]}}, "ncaa", "NCAA Men's Basketball", "u", (now, datetime(2026, 12, 22, tzinfo=timezone.utc)))
    assert out[0]["table"] == {"home": {"pos": 1, "league": "ESPN poll rank (AP Top 25 / CFP)", "short": "rank", "labelled": True}}
    ev["competitors"][0]["rank"] = 99
    out = espn.team_events({"events": {"20261221": [ev]}}, "ncaa", "NCAA Men's Basketball", "u", (now, datetime(2026, 12, 22, tzinfo=timezone.utc)))
    assert "table" not in out[0]
