from collect import predicd, standings
from collect.football import merge
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

TXT = ("|01.01. 12:30|-->|Arsenal FC|-->|Fulham|-|Match Info|Competition:|Premier League|Win Probability:|60%|20%|20%|"
       "Goal Probability:|18%|0-1|Arsenal FC (1.)|Form:|No matches yet|Expected Goals:|Fulham (14.)|Form:|No matches yet|"
       "|01.01. 15:00|-->|Chesterfield FC|-->|Cheltenham Town|-|Match Info|Competition:|FA Cup|Win Probability:|50%|25%|25%|"
       "Goal Probability:|18%|0-1|Expected Goals:|")


def test_predicd_page_carries_the_league_place_beside_each_team():
    got = predicd.parse_text(TXT, 2026)
    assert (got[0]["home_pos"], got[0]["away_pos"]) == (1, 14)
    assert (got[1]["home_pos"], got[1]["away_pos"]) == (None, None)       # Predicd shows no place for cup games


def test_merge_keeps_the_positions_on_the_fixture():
    now = datetime(2026, 1, 1, 9, 0, tzinfo=ZoneInfo("Europe/Dublin"))
    p = predicd.parse_text(TXT, 2026)
    out = merge([], p, now)
    assert out[0]["positions"] == {"home": 1, "away": 14} and "positions" not in out[1]


def _fx(comp, home, away, pos=None, sport="football"):
    f = {"sport": sport, "competition": comp, "home": home, "away": away, "models": []}
    if pos:
        f["positions"] = {"home": pos[0], "away": pos[1]}
    return f


def test_league_game_shows_plain_numbers():
    fx = [_fx("Premier League", "Arsenal", "Fulham", (1, 14))]
    assert standings.attach(fx) == 1
    assert fx[0]["table"] == {"home": {"pos": 1, "league": "Premier League", "short": "PL", "labelled": False},
                              "away": {"pos": 14, "league": "Premier League", "short": "PL", "labelled": False}}


def test_cup_tie_borrows_places_from_the_clubs_league_games_and_labels_them():
    fx = [_fx("League One", "Wigan Athletic", "Bolton", (18, 5)), _fx("Premier League", "Arsenal", "Fulham", (1, 14)),
          _fx("FA Cup", "Wigan Athletic FC", "Arsenal"), _fx("FA Cup", "Unknown Town", "Nobody")]
    standings.attach(fx)
    t = fx[2]["table"]
    assert t["home"]["pos"] == 18 and t["home"]["short"] == "L1" and t["home"]["labelled"]
    assert t["away"]["pos"] == 1 and t["away"]["labelled"]
    assert "table" not in fx[3]


def test_cup_tie_between_clubs_of_one_league_shows_only_the_numbers():
    fx = [_fx("League Two", "Chesterfield FC", "Cheltenham Town", (3, 13)), _fx("FA Cup", "Chesterfield", "Cheltenham")]
    standings.attach(fx)
    t = fx[1]["table"]
    assert t["home"]["pos"] == 3 and t["away"]["pos"] == 13
    assert not t["home"]["labelled"] and not t["away"]["labelled"]


def test_generic_shared_word_is_not_a_match_and_women_and_internationals_are_skipped():
    fx = [_fx("La Liga", "Athletic Club", "Getafe", (9, 7)), _fx("FA Cup", "Dover Athletic", "Getafe"),
          _fx("Women's Super League", "Arsenal Women", "Fulham Women", (1, 2)),
          _fx("UEFA Nations League", "Wales", "Norway", (1, 2))]
    standings.attach(fx)
    assert "home" not in fx[1]["table"] and fx[1]["table"]["away"]["pos"] == 7
    assert "table" not in fx[2] and "table" not in fx[3]
