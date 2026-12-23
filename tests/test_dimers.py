import json
from datetime import datetime, timedelta, timezone

from collect import dimers

UTC = timezone.utc
NOW = datetime(2026, 12, 25, 9, tzinfo=UTC)


def _list_html(events):
    ld = [{"@type": "SportsEvent", "url": u, "startDate": s, "homeTeam": {"name": h}, "awayTeam": {"name": a}} for u, s, h, a in events]
    return f'<html><script type="application/ld+json">{json.dumps(ld)}</script></html>'


GAME = """<section><div class="match-scoreboard__teams">
<div class="match-scoreboard__team"><img src="x"/><strong>Spurs</strong></div>
<div class="match-scoreboard__scores"><span>Predicted score</span> <div><b class="match-scoreboard__score">108</b><span>:</span><b class="match-scoreboard__score">112</b></div></div>
<div class="match-scoreboard__team"><img src="y"/><strong>Knicks</strong></div></div></section>
<section class="match-market" data-market="spread"><meter value="47.1" aria-label="Spurs +1.5 win probability">47.1%</meter></section>
<section class="match-market" data-market="moneyline" aria-labelledby="x"><table><tr><td><meter min="0" max="100" value="41.2" aria-label="Spurs win probability">41.2%</meter></td>
<td><a aria-label="Spurs +140 at bet365"><strong>+140</strong></a></td></tr>
<tr><td><meter min="0" max="100" value="58.8" aria-label="Knicks win probability">58.8%</meter></td><td><strong>-160</strong></td></tr></table></section>"""


def test_parse_list_reads_json_ld_events():
    html = _list_html([("https://www.dimers.com/nba/predictions/a", "2026-12-25T17:00:00Z", "Knicks", "Spurs")])
    g = dimers.parse_list(html)
    assert g == [{"url": "https://www.dimers.com/nba/predictions/a", "home": "Knicks", "away": "Spurs", "start": datetime(2026, 12, 25, 17, tzinfo=UTC)}]


def test_parse_game_maps_scores_and_win_pct_by_team_name_not_position():
    r = dimers.parse_game(GAME, "Knicks", "Spurs")
    assert r == {"home_score": 112, "away_score": 108, "home_pct": 58.8, "away_pct": 41.2}


def test_parse_game_is_none_without_score_or_moneyline_or_teams():
    assert dimers.parse_game("<html></html>", "Knicks", "Spurs") is None
    assert dimers.parse_game(GAME, "Lakers", "Spurs") is None
    assert dimers.parse_game(GAME.replace('data-market="moneyline"', 'data-market="spread"'), "Knicks", "Spurs") is None


def test_parse_game_without_a_published_score_still_gives_win_pct():
    r = dimers.parse_game(GAME.replace("Predicted score", "vs."), "Knicks", "Spurs")
    assert r == {"home_pct": 58.8, "away_pct": 41.2, "home_score": None, "away_score": None}


def _fx(home, away, hours=17):
    return {"sport": "nba", "home": home, "away": away, "kickoff": datetime(2026, 12, 25, hours, tzinfo=UTC), "models": []}


def test_attach_matches_espn_names_by_nickname_and_builds_model_without_odds():
    fx = [_fx("New York Knicks", "San Antonio Spurs")]
    g = [{"url": "u", "home": "Knicks", "away": "Spurs", "start": datetime(2026, 12, 25, 17, tzinfo=UTC),
          "result": dimers.parse_game(GAME, "Knicks", "Spurs")}]
    assert dimers.attach(fx, g, NOW) == 1
    m = fx[0]["models"][0]
    assert m["name"] == "Dimers" and m["kind"] == "statistical-model"
    assert m["probs"] == {"home": 58.8, "away": 41.2} and m["score"] == {"home": 112, "away": 108}
    assert set(m) == {"name", "kind", "source", "url", "fetched_at", "probs", "score"}   # nothing about prices or lines
    assert "140" not in json.dumps(m, default=str) and "bet365" not in json.dumps(m, default=str)


def test_attach_handles_multiword_nicknames_and_rejects_wrong_day_or_teams():
    fx = [_fx("Portland Trail Blazers", "Boston Celtics"), _fx("LA Clippers", "Golden State Warriors", 3)]
    res = {"home_score": 100, "away_score": 99, "home_pct": 50.0, "away_pct": 50.0}
    g = [{"url": "u", "home": "Trail Blazers", "away": "Celtics", "start": datetime(2026, 12, 25, 18, tzinfo=UTC), "result": res},
         {"url": "v", "home": "Clippers", "away": "Warriors", "start": datetime(2026, 12, 25, 3, tzinfo=UTC) + timedelta(days=1), "result": res}]
    assert dimers.attach(fx, g, NOW) == 1
    assert fx[0]["models"] and not fx[1]["models"]     # the second game is a day away: not the same fixture


def test_collect_fetches_only_games_in_window_and_never_raises():
    html = _list_html([("https://www.dimers.com/nba/predictions/a", "2026-12-25T17:00:00Z", "Knicks", "Spurs"),
                       ("https://www.dimers.com/nba/predictions/b", "2026-12-28T17:00:00Z", "Lakers", "Suns")])
    seen = []

    def fetch(url):
        seen.append(url)
        return (200, html if url == dimers.LIST_URL else GAME)

    fx = [_fx("New York Knicks", "San Antonio Spurs")]
    notes = dimers.collect(fx, fetch, NOW, (NOW, NOW + timedelta(hours=24)), sports=("nba",))
    assert seen == [dimers.LIST_URL, "https://www.dimers.com/nba/predictions/a"]
    assert fx[0]["models"] and "1 attached" in notes[0]
    assert "no Dimers NBA model" in dimers.collect(fx, lambda u: (403, ""), NOW, (NOW, NOW + timedelta(hours=24)), sports=("nba",))[0]

    def boom(url):
        raise RuntimeError("x")
    assert "failed" in dimers.collect(fx, boom, NOW, (NOW, NOW + timedelta(hours=24)), sports=("nba",))[0]


def test_attach_nhl_nfl_second_model_without_score_and_sport_isolation():
    res = {"home_score": None, "away_score": None, "home_pct": 47.7, "away_pct": 52.3}
    fx = [{"sport": "nhl", "home": "Florida Panthers", "away": "Tampa Bay Lightning", "kickoff": datetime(2026, 12, 26, 23, tzinfo=UTC),
           "models": [{"name": "Odds Shark computer pick"}]},
          {"sport": "nba", "home": "Florida Panthers", "away": "Tampa Bay Lightning", "kickoff": datetime(2026, 12, 26, 23, tzinfo=UTC), "models": []}]
    g = [{"url": "u", "home": "Panthers", "away": "Lightning", "start": datetime(2026, 12, 26, 23, tzinfo=UTC), "result": res}]
    assert dimers.attach(fx, g, NOW, "nhl") == 1
    m = fx[0]["models"][1]
    assert m["name"] == "Dimers" and m["probs"] == {"home": 47.7, "away": 52.3} and "score" not in m
    assert not fx[1]["models"]                      # an NBA fixture is never given an NHL model
    assert dimers.attach(fx, g, NOW, "nhl") == 0    # idempotent


def test_collect_runs_each_sport_and_reports_per_sport_notes():
    nhl = _list_html([("https://www.dimers.com/nhl/predictions/a", "2026-12-25T23:00:00Z", "Panthers", "Lightning")])
    seen = []

    def fetch(url):
        seen.append(url)
        if url == dimers.list_url("nhl"):
            return 200, nhl
        if url.endswith("/nhl/predictions/a"):
            return 200, GAME.replace("Knicks", "Panthers").replace("Spurs", "Lightning").replace("Predicted score", "vs.")
        return 200, _list_html([])

    fx = [{"sport": "nhl", "home": "Florida Panthers", "away": "Tampa Bay Lightning", "kickoff": datetime(2026, 12, 25, 23, tzinfo=UTC), "models": []}]
    notes = dimers.collect(fx, fetch, NOW, (NOW, NOW + timedelta(hours=24)))
    assert [n.split(":")[0] for n in notes] == ["dimers.com NBA", "dimers.com NHL", "dimers.com NFL"]
    assert "1 attached to 1 ESPN NHL" in notes[1] and "0 with a projected score" in notes[1]
    assert fx[0]["models"][0]["probs"]["home"] == 58.8
