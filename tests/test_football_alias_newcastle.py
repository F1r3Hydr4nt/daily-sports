from collect.football import same_team


def test_newcastle_red_bulls_is_falcons():
    assert same_team("Newcastle Red Bulls", "Newcastle Falcons")
    assert not same_team("Newcastle Red Bulls", "Newcastle United")
