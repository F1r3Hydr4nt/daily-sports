from collect.flashscore import parse_pick


def test_writer_short_stem_hamburg_for_hamburger_sv():
    t = "backing Hamburg to win has plenty of appeal."
    p = parse_pick(t, "Hamburger SV", "Schalke")
    assert p["market"] == "Match result" and p["covers"] == ["home"]
