from datetime import datetime, timezone

from collect import vibrez
from src.preview import rugby_agree, rugby_agree_names
from src.schema import parse_fixture

NOW = datetime(2026, 12, 21, 9, 0, tzinfo=timezone.utc)
PAGE = ('<html><head><title>Racing 92 - Vannes: Analyse des statistiques et pronostics</title>'
        '<script>{"datePublished":"2026-12-17T18:36:10+0100"}</script></head><body><article>Top 14\\nPublié le 17 décembre'
        '<p>Notre pronostic</p><p>Légère faveur pour le Racing 92.</p>Articles les plus populaires : x</article></body></html>')
LISTING = ('<a href="https://vibrez-rugby.com/racing-92-vannes-analyse-des-statistiques-et-pronostics-2/">a</a>'
           '<a href="https://vibrez-rugby.com/racing-92-vannes-analyse-des-statistiques-et-pronostics-2/">a</a>'
           '<a href="https://vibrez-rugby.com/top-14-bayonne-humilie-perpignan/">x</a>')


def fx(h, a, comp="French Top 14"):
    return {"sport": "rugby", "competition": comp, "home": h, "away": a, "models": []}


def test_links_deduped_and_only_analysis_articles():
    assert vibrez.article_links(LISTING) == ["https://vibrez-rugby.com/racing-92-vannes-analyse-des-statistiques-et-pronostics-2/"]


def test_article_parses_teams_and_text():
    a = vibrez.article(PAGE)
    assert (a["home"], a["away"]) == ("Racing 92", "Vannes") and "Légère faveur" in a["text"] and "populaires" not in a["text"]
    assert vibrez.article("<title>Top 14 : Bayonne humilie</title>") is None


def test_name_mapping_to_espn_names():
    arts = [("u1", {"home": "Stade Français", "away": "Toulouse", "title": "t", "published": "", "text": "x"}),
            ("u2", {"home": "Castres", "away": "Bordeaux-Bègles", "title": "t", "published": "", "text": "x"})]
    fixtures = [fx("Stade Francais Paris", "Stade Toulousain"), fx("Bordeaux Begles", "Castres Olympique")]  # second is swapped
    n, un, raw = vibrez.attach_articles(fixtures, arts)
    assert n == 2 and not un and raw["Bordeaux Begles v Castres Olympique"]["swapped"] is True


def test_only_top_14_fixtures_and_unmatched_listed():
    n, un, _ = vibrez.attach_articles([fx("Leinster", "Ulster", "United Rugby Championship")],
                                      [("u", {"home": "Leinster", "away": "Ulster", "title": "t", "published": "", "text": ""})])
    assert n == 0 and un == ["Leinster v Ulster"]


def test_apply_lean_makes_marginless_pick_model_that_passes_schema():
    f = fx("Racing 92", "Vannes")
    f["vibrez_preview"] = {"url": "u"}
    f["kickoff"] = NOW
    f["status"] = "scheduled"
    assert vibrez.apply([f], {"Racing 92 v Vannes": {"lean": "home", "strengths": {"home": "a"}, "synopsis": "s"}}, NOW.isoformat()) == 1
    assert f["models"][0]["pick"] == {"winner": "home", "margin": None}
    f["models"][0]["fetched_at"] = NOW
    parse_fixture(f)


def test_lean_none_adds_no_model():
    f = fx("A", "B")
    f["vibrez_preview"] = {"url": "u"}
    vibrez.apply([f], {"A v B": {"lean": "none", "synopsis": "close"}}, "t")
    assert f["models"] == [] and f["vibrez_preview"]["synopsis"] == "close"


def test_agreement_needs_two_sources_and_same_side():
    P = lambda w: {"name": "Vibrez Rugby", "pick": {"winner": w, "margin": None}}  # noqa: E731
    R = lambda h, a: {"name": "Rugby4Cast", "probs": {"home": h, "away": a}}  # noqa: E731
    assert rugby_agree({"models": [P("home"), R(70, 28)]}) == "home"
    assert rugby_agree_names({"models": [P("home"), R(70, 28)]}) == ["Rugby4Cast", "Vibrez Rugby"]
    assert rugby_agree({"models": [P("away"), R(70, 28)]}) is None
    assert rugby_agree({"models": [P("home")]}) is None


def test_collect_never_raises_and_reports():
    f = [fx("Racing 92", "Vannes")]
    raw, notes = vibrez.collect(f, lambda u: (403, ""), NOW)
    assert raw == {} and "HTTP 403" in notes[0]
    raw, notes = vibrez.collect(f, lambda u: (_ for _ in ()).throw(RuntimeError("x")), NOW)
    assert "failed" in notes[0]


def test_collect_end_to_end_skips_stale():
    f = [fx("Racing 92", "Vannes")]
    fetch = lambda u: (200, LISTING) if "pronostic-rugby" in u else (200, PAGE)  # noqa: E731
    raw, notes = vibrez.collect(f, fetch, datetime(2026, 12, 18, 9, 0, tzinfo=timezone.utc))
    assert "Racing 92 v Vannes" in raw and "1 attached" in notes[0]
    raw, notes = vibrez.collect([fx("Racing 92", "Vannes")], fetch, datetime(2027, 1, 20, tzinfo=timezone.utc))
    assert raw == {}
