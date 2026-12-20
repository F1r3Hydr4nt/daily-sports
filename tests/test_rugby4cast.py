import json
from datetime import datetime, timezone

from collect import rugby4cast as r4

NOW = datetime(2026, 12, 19, 9, 0, tzinfo=timezone.utc)
ARCH = json.dumps({"posts": [
    {"slug": "gloucester-v-saracens-and-leinster", "post_date": "2026-12-18T08:02:00.000Z", "title": "Preview"},
    {"slug": "weekend-predictions-e1a", "post_date": "2026-12-18T07:01:00.000Z", "title": "Weekend Predictions"},
    {"slug": "weekend-predictions-2b3", "post_date": "2026-12-11T07:01:00.000Z", "title": "Weekend Predictions"}]})


def test_latest_post_picks_newest_weekend_predictions():
    assert r4.latest_post(ARCH, NOW)["url"].endswith("/weekend-predictions-e1a")


def test_latest_post_ignores_stale():
    assert r4.latest_post(ARCH, datetime(2026, 12, 30, tzinfo=timezone.utc)) is None


def test_latest_post_bad_json():
    assert r4.latest_post("<html>", NOW) is None


def test_image_urls_keeps_prediction_tables_only():
    html = ('<img src="https://substackcdn.com/image/fetch/x/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fa_840x717.png">'
            '<img src="https://substackcdn.com/image/fetch/x/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fb_1584x199.jpeg">'
            '<img src="https://www.facebook.com/tr?id=1">')
    assert len(r4.image_urls(html)) == 1


FX = lambda h, a: {"sport": "rugby", "home": h, "away": a, "models": []}  # noqa: E731


def test_attach_in_either_orientation_and_unmatched():
    fx = [FX("Gloucester Rugby", "Saracens"), FX("Benetton Treviso", "Zebre")]
    ms = [{"home": "Gloucester Rugby", "away": "Saracens", "home_score": 31, "away_score": 22, "home_pct": 68, "away_pct": 30},
          {"home": "Zebre", "away": "Benetton Treviso", "home_score": 23, "away_score": 28, "home_pct": 35, "away_pct": 63},
          {"home": "Nobody", "away": "Else", "home_score": 1, "away_score": 2, "home_pct": 50, "away_pct": 50}]
    n, un = r4.attach(fx, ms, "https://x", "2026-12-19T09:00:00+00:00")
    assert n == 2 and un == ["Nobody v Else"]
    assert fx[0]["models"][0]["probs"] == {"home": 68.0, "away": 30.0}
    m = fx[1]["models"][0]  # Zebre listed home in the image, away in the fixture: flipped
    assert m["probs"] == {"home": 63.0, "away": 35.0} and m["score"] == {"home": 28, "away": 23}


def test_attach_replaces_previous_rugby4cast_model_only():
    f = FX("Leinster", "Glasgow Warriors")
    f["models"] = [{"name": "Planet Rugby"}, {"name": "Rugby4Cast"}]
    r4.attach([f], [{"home": "Leinster", "away": "Glasgow", "home_score": 34, "away_score": 16, "home_pct": 85, "away_pct": 14}], "u", "t")
    assert [m["name"] for m in f["models"]] == ["Planet Rugby", "Rugby4Cast"]


def test_collect_never_raises_and_reports():
    fx = [FX("A", "B")]
    post, saved, notes = r4.collect(fx, lambda u: (403, ""), lambda u, p: False, NOW, "out/x")
    assert post is None and saved == [] and "HTTP 403" in notes[0]
    post, saved, notes = r4.collect(fx, lambda u: (_ for _ in ()).throw(RuntimeError("boom")), lambda u, p: True, NOW, "out/x")
    assert "failed" in notes[0]


def test_collect_downloads_images():
    html = '<img src="https://substackcdn.com/image/fetch/x/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fa_840x717.png">'
    fetch = lambda u: (200, ARCH) if "archive" in u else (200, html)  # noqa: E731
    got = []
    post, saved, notes = r4.collect([FX("A", "B")], fetch, lambda u, p: got.append(p) or True, NOW, "out/r")
    assert saved == ["out/r/01.png"] and post["title"] == "Weekend Predictions"


def test_bristol_bears_is_bristol_rugby():
    from collect.football import same_team
    assert same_team("Bristol Bears", "Bristol Rugby") and same_team("Bristol Rugby", "Bristol Bears")
    assert not same_team("Bristol Bears", "Bristol City")
