"""Planet Rugby predictions (writers' picks, human-pick) and previews for rugby fixtures. Parsers are pure; no network."""
import json
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from collect import planetrugby as pr
from src.build import build
from src.schema import parse_fixture

ROUND = [
    "PREM Rugby, round six: Predictions, teams, kick-off times, how to watch and referee appointments",
    "Friday",
    "Newcastle Red Bulls v Bath",
    "Prediction: Bath by five",
    "Newcastle Red Bulls: 15 Josh Hodge, 14 Christian Wade, 13 Chris Harris",
    "Replacements: 16 Zuriel Togiatama, 17 Tom West",
    "Bath: 15 Ciaran Donoghue, 14 Henry Arundell",
    "Venue: Kingston Park",
    "Kick-off: 19:45 GMT",
    "Referee: Anthony Woodthorpe",
    "How to watch: Live on TNT Sports 1, UHD and HBO Max",
    "England legend names 'unbelievable athlete' as World Cup bolter",
    "Saturday",
    "Leicester Tigers v Sale Sharks",
    "Prediction: Leicester by 12",
    "Venue: Mattioli Woods Welford Road",
    "Kick-off: 15:05 GMT",
    "Northampton Saints v Exeter Chiefs",
    "Prediction:\xa0draw",
    "Venue: Franklin's Gardens",
    "Racing v Vannes",
    "Prediction: Racing by twenty-two",
]


def test_number_words_and_digits():
    assert [pr.number(x) for x in ("5", "five", "twelve", "twenty-two", "thirty", "x")] == [5, 5, 12, 22, 30, None]


def test_round_article_gives_winner_margin_and_match_details():
    ms = {(m["home"], m["away"]): m for m in pr.parse_round(ROUND)}
    m = ms[("Newcastle Red Bulls", "Bath")]
    assert (m["winner"], m["margin"], m["pick_text"]) == ("away", 5, "Bath by five")
    assert m["venue"] == "Kingston Park" and m["kickoff"] == "19:45 GMT" and m["referee"] == "Anthony Woodthorpe"
    assert m["broadcast"].startswith("Live on TNT") and m["lineups"] is True
    assert ms[("Leicester Tigers", "Sale Sharks")]["winner"] == "home" and ms[("Leicester Tigers", "Sale Sharks")]["margin"] == 12
    assert ms[("Northampton Saints", "Exeter Chiefs")]["winner"] == "draw"
    assert ms[("Racing", "Vannes")]["margin"] == 22
    assert ms[("Leicester Tigers", "Sale Sharks")]["lineups"] is False


def test_round_article_ignores_headings_that_are_not_matches():
    assert pr.parse_round(["Friday", "Prediction: Bath by five", "Venue: X"]) == []
    # a winner that is neither team is dropped rather than guessed
    assert pr.parse_round(["A v B", "Prediction: Zzz by five"]) == []


SINGLE_TITLE = "France v South Africa prediction: 'Sheer' Springbok anger to fall short to French passion"
SINGLE = [
    "France and South Africa meet in the first Nations Championship final at Twickenham on Sunday.",
    "Where the game will be won",
    "Prediction",
    "This is a tough one to call, because it comes down to sheer Springbok anger against French passion and desire; the Boks are "
    "furious, but France want revenge. France 33-24 South Africa.",
    "The teams",
    "South Africa: 15 Sacha Feinberg-Mngomezulu, 14 Kurt-Lee Arendse",
    "Venue: Allianz Stadium, Twickenham",
    "Kick-off: 16:40 (UK)",
    "Referee: Karl Dickson (RFU)",
]


def test_single_match_article_gives_the_predicted_scoreline():
    m = pr.parse_single(SINGLE_TITLE, SINGLE)
    assert (m["home"], m["away"], m["score"]) == ("France", "South Africa", {"home": 33, "away": 24})
    assert m["venue"] == "Allianz Stadium, Twickenham" and "Springbok anger" in m["prose"] and "Feinberg" not in m["prose"]


def test_single_match_without_a_scoreline_is_skipped():
    assert pr.parse_single(SINGLE_TITLE, [x for x in SINGLE if "33-24" not in x]) is None
    assert pr.parse_single("England predicted team v All Blacks: Borthwick", SINGLE) is None


def test_scoreline_names_are_mapped_to_the_title_order():
    m = pr.parse_single("South Africa v France prediction: x", SINGLE)
    assert m["score"] == {"home": 24, "away": 33}


SITEMAP = ("<urlset>"
           "<url><loc><![CDATA[https://www.planetrugby.com/news/prem-rugby-round-six-predictions-teams-kick-off-times-how-to-watch-and-referee-appointments-3]]></loc><lastmod>2026-12-18T12:21:30Z</lastmod></url>"
           "<url><loc><![CDATA[https://www.planetrugby.com/news/prem-rugby-round-six-predictions-teams-kick-off-times-how-to-watch-and-referee-appointments-2]]></loc><lastmod>2026-12-04T12:33:00Z</lastmod></url>"
           "<url><loc><![CDATA[https://www.planetrugby.com/news/prem-rugby-round-six-predictions-teams-kick-off-times-how-to-watch-and-referee-appointments]]></loc><lastmod>2026-12-17T12:33:00Z</lastmod></url>"
           "<url><loc><![CDATA[https://www.planetrugby.com/news/urc-2026-26-round-seven-predictions-teams-kick-off-times-how-to-watch-and-referee-appointments]]></loc><lastmod>2026-12-17T14:48:00Z</lastmod></url>"
           "<url><loc><![CDATA[https://www.planetrugby.com/news/france-v-south-africa-prediction-sheer-springbok-anger]]></loc><lastmod>2026-12-17T09:00:00Z</lastmod></url>"
           "<url><loc><![CDATA[https://www.planetrugby.com/news/england-predicted-team-v-all-blacks-steve-borthwick]]></loc><lastmod>2026-12-17T09:00:00Z</lastmod></url>"
           "<url><loc><![CDATA[https://www.planetrugby.com/news/best-wingers-in-rugby-union]]></loc><lastmod>2026-12-17T12:01:00Z</lastmod></url>"
           "<url><loc><![CDATA[https://www.planetrugby.com/news/ireland-v-wallabies-prediction-old]]></loc><lastmod>2026-11-27T09:00:00Z</lastmod></url>"
           "</urlset>")
NOW = datetime(2026, 12, 18, 13, 0, tzinfo=timezone.utc)


def test_discovery_picks_recent_round_and_match_prediction_articles_only():
    urls = pr.candidate_urls(pr.sitemap_items(SITEMAP), NOW)
    tails = [u.rsplit("/", 1)[1] for u in urls]
    assert tails[0].endswith("appointments-3")                       # newest first
    assert not any(t.endswith("appointments-2") for t in tails)       # an older re-issue of the same round is dropped
    assert any(t.startswith("urc-2026-26-round-seven") for t in tails)
    assert any(t.startswith("france-v-south-africa-prediction") for t in tails)
    assert not any("predicted-team" in t or "best-wingers" in t or "ireland-v-wallabies" in t for t in tails)


def test_article_extracts_body_lines_title_author_and_date():
    html = ('<html><head><meta property="og:title" content="PREM Rugby, round six: Predictions" />'
            '<meta property="article:published_time" content="2026-12-18T12:21:30+00:00" />'
            '<meta name="author" content="Adam Kyriacou" /></head><body><nav>Home News</nav>'
            '<article class="x ps-article-content"><p>Newcastle v Bath</p><p>Prediction:&nbsp;Bath by five</p>'
            '<script>var x=1</script></article></body></html>')
    a = pr.article(html)
    assert a["title"].startswith("PREM Rugby") and a["author"] == "Adam Kyriacou" and a["published"].startswith("2026-12-18")
    assert a["lines"] == ["Newcastle v Bath", "Prediction: Bath by five"]


# ---- attaching ---------------------------------------------------------------------------------------------------

def _fx(home, away, **kw):
    return {"sport": "rugby", "competition": "Gallagher Prem", "home": home, "away": away, "kickoff": datetime(2026, 12, 18, 19, 45, tzinfo=timezone.utc),
            "status": "scheduled", "sources": [], "models": [], **kw}


def _parsed():
    art = {"title": "PREM Rugby, round six", "author": "A B", "published": "2026-12-18T12:21:30+00:00", "lines": ROUND}
    return [("https://www.planetrugby.com/news/round", art, m) for m in pr.parse_round(ROUND)]


def test_attach_adds_a_pick_model_and_preview_by_team_name():
    fx = [_fx("Newcastle Red Bulls", "Bath Rugby"), _fx("Leicester Tigers", "Sale Sharks"), _fx("Bristol Bears", "Harlequins")]
    n, unmatched, raw = pr.attach(fx, _parsed(), "2026-12-18T13:00:00+00:00")
    assert n == 2
    m = fx[0]["models"][0]
    assert (m["name"], m["kind"], m["pick"]) == ("Planet Rugby", "human-pick", {"winner": "away", "margin": 5})
    assert fx[0]["rugby_preview"]["venue"] == "Kingston Park" and fx[0]["rugby_preview"]["lineups"] is True
    assert fx[1]["models"][0]["pick"] == {"winner": "home", "margin": 12}
    assert fx[2]["models"] == [] and "rugby_preview" not in fx[2]
    assert "Racing v Vannes" in unmatched and "Newcastle Red Bulls v Bath" not in unmatched
    assert "Bath by five" in raw["Newcastle Red Bulls v Bath Rugby"]["pick"]


def test_attach_handles_swapped_home_and_away_and_ignores_other_sports():
    fx = [_fx("Bath Rugby", "Newcastle Red Bulls"), {**_fx("Newcastle Red Bulls", "Bath"), "sport": "football"}]
    pr.attach(fx, _parsed(), "t")
    assert fx[0]["models"][0]["pick"] == {"winner": "home", "margin": 5}      # Bath is home here, and Bath was picked
    assert fx[1]["models"] == []


def test_single_match_score_beats_a_round_pick_and_is_flipped_when_swapped():
    art = {"title": SINGLE_TITLE, "author": "James While", "published": "2026-12-19T09:00:00+00:00", "lines": SINGLE}
    single = pr.parse_single(SINGLE_TITLE, SINGLE)
    round_ = {"home": "France", "away": "South Africa", "winner": "away", "margin": 3, "pick_text": "South Africa by three"}
    fx = [_fx("South Africa", "France", competition="Nations Championship")]
    pr.attach(fx, [("u1", {"published": "2026-12-18T00:00:00+00:00"}, round_), ("u2", art, single)], "t")
    assert len(fx[0]["models"]) == 1 and fx[0]["models"][0]["score"] == {"home": 24, "away": 33}
    assert fx[0]["rugby_preview"]["kind"] == "single"


def test_reattaching_does_not_stack_planet_models():
    fx = [_fx("Leicester Tigers", "Sale Sharks")]
    pr.attach(fx, _parsed(), "t")
    pr.attach(fx, _parsed(), "t")
    assert len(fx[0]["models"]) == 1


def test_synopsis_file_is_applied_by_fixture_names_and_trimmed():
    fx = [_fx("Leicester Tigers", "Sale Sharks")]
    pr.attach(fx, _parsed(), "t")
    n = pr.synopsis_apply(fx, {"Leicester Tigers v Sale Sharks": {"strengths": {"home": "Strong pack."}, "synopsis": "Tigers at home."}})
    assert n == 1 and fx[0]["rugby_preview"]["strengths"] == {"home": "Strong pack."} and fx[0]["rugby_preview"]["synopsis"] == "Tigers at home."


# ---- schema + page -----------------------------------------------------------------------------------------------

def test_schema_accepts_a_pick_model_and_rejects_a_bad_one():
    ok = {"name": "Planet Rugby", "kind": "human-pick", "source": "planetrugby.com", "url": "u",
          "fetched_at": datetime(2026, 12, 18, tzinfo=timezone.utc), "pick": {"winner": "home", "margin": 5}}
    f = {"sport": "rugby", "home": "A", "away": "B", "kickoff": datetime(2026, 12, 18, tzinfo=timezone.utc), "status": "scheduled", "models": [ok]}
    parse_fixture(f)
    for bad in ({"winner": "x", "margin": 5}, {"winner": "home", "margin": -1}, {"winner": "home"}):
        try:
            parse_fixture({**f, "models": [{**ok, "pick": bad}]})
        except ValueError:
            continue
        raise AssertionError(f"accepted {bad}")


NOWD = datetime(2026, 12, 18, 9, 0, tzinfo=ZoneInfo("Europe/Dublin"))


def _page(tmp_path, fx):
    base = {"sport": "rugby", "competition": "Gallagher Prem", "kickoff": "2026-12-18T19:45:00+00:00", "status": "scheduled", "sources": []}
    p = tmp_path / "f.json"
    p.write_text(json.dumps({"fixtures": [{**base, **f} for f in fx], "skipped": []}))
    out = tmp_path / "i.html"
    assert build(str(p), str(out), NOWD)["ok"]
    return out.read_text()


PICK_MODEL = {"name": "Planet Rugby", "kind": "human-pick", "source": "planetrugby.com", "url": "https://www.planetrugby.com/news/round",
              "fetched_at": "2026-12-18T08:00:00+00:00", "pick": {"winner": "away", "margin": 5}}


def test_page_shows_the_pick_as_a_writers_pick_and_bolds_the_favourite(tmp_path):
    html = _page(tmp_path, [{"home": "Newcastle Red Bulls", "away": "Bath Rugby", "models": [PICK_MODEL],
                             "rugby_preview": {"source": "planetrugby.com", "url": "https://www.planetrugby.com/news/round", "title": "t", "author": "Adam Kyriacou",
                                               "kind": "round", "venue": "Kingston Park", "kickoff": "19:45 GMT", "referee": "Anthony Woodthorpe", "lineups": True,
                                               "strengths": {"home": "Hosts at home.", "away": "Strong bench."}, "synopsis": "Bath favoured by five."}}])
    assert "Bath Rugby by 5" in html and "writers&#x27; pick" in html or "writers' pick" in html
    assert '<strong class="fav" title="Model favourite">Bath Rugby</strong>' in html
    assert "Kingston Park" in html and "Anthony Woodthorpe" in html and "Line-ups announced" in html
    assert "Preview synopsis" in html and "Bath favoured by five." in html and "written by Claude" in html
    assert 'data-margin="5.00"' in html


def test_page_shows_a_planet_rugby_score_without_decimals(tmp_path):
    m = {**PICK_MODEL}
    del m["pick"]
    m["score"] = {"home": 33, "away": 24}
    html = _page(tmp_path, [{"home": "France", "away": "South Africa", "competition": "Nations Championship", "models": [m]}])
    assert "33 - 24" in html and "published by Planet Rugby" in html


def test_rugby_row_without_synopsis_still_links_the_article(tmp_path):
    html = _page(tmp_path, [{"home": "A", "away": "B", "models": [PICK_MODEL],
                             "rugby_preview": {"source": "planetrugby.com", "url": "https://www.planetrugby.com/news/round", "title": "t", "kind": "round"}}])
    assert "https://www.planetrugby.com/news/round" in html and "Planet Rugby" in html


def test_collect_reads_sitemap_articles_attaches_and_reports(tmp_path):
    round_html = ('<html><head><meta property="og:title" content="PREM Rugby, round six: Predictions" /></head><body><article class="ps-article-content">'
                  + "".join(f"<p>{x}</p>" for x in ROUND) + "</article></body></html>")
    pages = {pr.SITEMAP: (200, SITEMAP),
             "https://www.planetrugby.com/news/prem-rugby-round-six-predictions-teams-kick-off-times-how-to-watch-and-referee-appointments-3": (200, round_html)}
    fx = [_fx("Newcastle Red Bulls", "Bath Rugby"), _fx("Leicester Tigers", "Sale Sharks")]
    raw, notes = pr.collect(fx, lambda u: pages.get(u, (404, "")), NOW, "t")
    assert fx[0]["models"][0]["pick"]["margin"] == 5 and fx[1]["models"][0]["pick"]["margin"] == 12
    assert set(raw) == {"Newcastle Red Bulls v Bath Rugby", "Leicester Tigers v Sale Sharks"}
    assert "articles read" in notes[0] and "2 attached" in notes[0]


def test_collect_reports_a_blocked_site_and_never_raises():
    fx = [_fx("A", "B")]
    raw, notes = pr.collect(fx, lambda u: (403, ""), NOW, "t")
    assert raw == {} and "HTTP 403" in notes[0] and fx[0]["models"] == []
    raw, notes = pr.collect([{"sport": "football", "home": "A", "away": "B"}], lambda u: (200, ""), NOW, "t")
    assert raw == {} and "no rugby fixtures" in notes[0]
