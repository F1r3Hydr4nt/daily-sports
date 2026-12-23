from datetime import datetime, timezone

from src.render import _models_cell

UTC = timezone.utc


def _fx(os_score, dim_probs, dim_score=None):
    dim = {"name": "Dimers", "kind": "statistical-model", "probs": dim_probs}
    if dim_score:
        dim["score"] = dim_score
    return {"sport": "nfl", "home": "Seattle Seahawks", "away": "Los Angeles Rams", "kickoff": datetime(2026, 12, 26, 1, 15, tzinfo=UTC),
            "models": [{"name": "Odds Shark computer pick", "kind": "statistical-model", "score": os_score}, dim]}


def test_models_that_favour_different_sides_are_flagged():
    cell = _models_cell(_fx({"home": 20.0, "away": 20.5}, {"home": 62.2, "away": 37.8}, {"home": 21, "away": 18}))
    assert "models favour different sides" in cell
    assert "projected score 21 - 18" in cell


def test_agreeing_models_are_not_flagged_and_a_missing_projected_score_shows_nothing():
    cell = _models_cell(_fx({"home": 25.0, "away": 23.0}, {"home": 63.5, "away": 36.5}))
    assert "favour different sides" not in cell and "projected score" not in cell
