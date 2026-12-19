from src.preview import rugby_agree


def fx(pr, r4):
    return {"sport": "rugby", "models": [pr, r4]}


PICK = lambda w: {"name": "Planet Rugby", "pick": {"winner": w, "margin": 5}}  # noqa: E731
R4 = lambda h, a: {"name": "Rugby4Cast", "probs": {"home": h, "away": a}}  # noqa: E731


def test_agree_when_same_winner():
    assert rugby_agree(fx(PICK("home"), R4(70, 28))) == "home"
    assert rugby_agree(fx(PICK("away"), R4(30, 66))) == "away"


def test_no_star_on_disagreement_or_single_model():
    assert rugby_agree(fx(PICK("away"), R4(59, 38))) is None
    assert rugby_agree({"models": [R4(70, 28)]}) is None
    assert rugby_agree({"models": [PICK("draw"), R4(50, 50)]}) is None


def test_planet_single_match_score_counts():
    f = fx({"name": "Planet Rugby", "score": {"home": 24, "away": 33}}, R4(20, 77))
    assert rugby_agree(f) == "away"
