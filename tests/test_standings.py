import json

from collect import standings

PAGE = ("<script>window['__espnfitt__']=" + json.dumps({"page": {"content": {"standings": {"groups": {"groups": [
    {"name": "2026-27 English Premier League", "standings": [
        {"team": {"displayName": "Arsenal"}}, {"team": {"displayName": "Manchester City"}},
        {"team": {"displayName": "Brighton & Hove Albion"}}]}]}}}}}) + ";</script>")


def test_parse_reads_positions_in_table_order():
    assert standings.parse(PAGE) == [("Arsenal", 1), ("Manchester City", 2), ("Brighton & Hove Albion", 3)]


def test_parse_of_garbage_is_empty():
    assert standings.parse("<html></html>") == []


def _table():
    return [{"team": "Arsenal", "pos": 1, "league": "Premier League", "short": "PL"},
            {"team": "Stockport County", "pos": 2, "league": "League One", "short": "L1"},
            {"team": "Stockport Town", "pos": 9, "league": "National League", "short": "NL"}]


def test_lookup_matches_spelling_variants_and_returns_none_when_unknown():
    t = _table()
    assert standings.lookup(t, "Arsenal FC")["pos"] == 1
    assert standings.lookup(t, "Stockport County FC")["short"] == "L1"
    assert standings.lookup(t, "Dover Athletic") is None


def test_attach_labels_league_games_plainly_and_cup_games_with_league():
    fx = [{"sport": "football", "competition": "Premier League", "home": "Arsenal", "away": "Unknown FC", "models": []},
          {"sport": "football", "competition": "FA Cup", "home": "Stockport County FC", "away": "Arsenal", "models": []},
          {"sport": "football", "competition": "UEFA Champions League", "home": "Arsenal", "away": "Nobody", "models": []},
          {"sport": "tennis", "competition": "ATP", "home": "A", "away": "B", "models": []}]
    n = standings.attach(fx, _table())
    assert fx[0]["table"] == {"home": {"pos": 1, "league": "Premier League", "short": "PL", "labelled": False}}
    assert fx[1]["table"]["home"]["labelled"] and fx[1]["table"]["away"]["short"] == "PL"
    assert fx[2]["table"]["home"]["labelled"]          # continental game: say which league the number is for
    assert "table" not in fx[3] and n == 3


def test_attach_skips_women_and_national_teams():
    fx = [{"sport": "football", "competition": "Women's Super League", "home": "Arsenal Women", "away": "Arsenal", "models": []},
          {"sport": "football", "competition": "UEFA Nations League", "home": "Arsenal", "away": "Arsenal", "models": []}]
    standings.attach(fx, _table())
    assert "table" not in fx[0] and "table" not in fx[1]


def test_a_shared_generic_word_is_not_a_match():
    t = _table() + [{"team": "Athletic Club", "pos": 9, "league": "La Liga", "short": "LL"},
                    {"team": "FC Cologne", "pos": 12, "league": "Bundesliga", "short": "BL"}]
    assert standings.lookup(t, "Dover Athletic") is None
    assert standings.lookup(t, "1. FC Köln")["pos"] == 12     # ESPN spells it 'FC Cologne'
