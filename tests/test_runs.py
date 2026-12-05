import json
from datetime import datetime
from zoneinfo import ZoneInfo

from src import runs
from src.build import build

D = ZoneInfo("Europe/Dublin")
at = lambda h, m: datetime(2026, 12, 5, h, m, tzinfo=D)


def test_status_done_pending_overdue():
    done = {"morning": at(9, 7).isoformat()}
    s = {r["key"]: r for r in runs.status(done, at(10, 0))}
    assert s["morning"]["state"] == "done" and s["morning"]["done_at"] == "09:07"
    assert s["lineups"]["state"] == "pending" and s["lineups"]["due"] == "13:30"
    s = {r["key"]: r for r in runs.status(done, at(14, 30))}
    assert s["lineups"]["state"] == "overdue"
    assert runs.status({}, at(9, 1))[0]["state"] == "pending"      # not overdue until 45 min after the due time


def test_mark_records_the_time_and_keeps_earlier_runs(tmp_path):
    p = tmp_path / "2026-12-05.json"
    runs.mark("morning", at(9, 7), str(p))
    runs.mark("lineups", at(13, 33), str(p))
    d = json.loads(p.read_text())
    assert set(d) == {"morning", "lineups"} and d["lineups"].startswith("2026-12-05T13:33")
    try:
        runs.mark("bogus", at(9, 0), str(p))
        assert False
    except ValueError:
        pass


def test_page_shows_which_runs_have_and_have_not_happened(tmp_path):
    m = {"name": "Predicd", "kind": "statistical-model", "source": "predicd.com", "url": "https://x/",
         "fetched_at": "2026-12-05T08:00:00+00:00", "probs": {"home": 70, "draw": 20, "away": 10}}
    p = tmp_path / "f.json"
    p.write_text(json.dumps({"fixtures": [{"sport": "football", "kickoff": "2026-12-05T15:00:00+00:00", "status": "scheduled",
                                           "sources": [], "home": "A", "away": "B", "competition": "Premier League", "models": [m]}],
                             "skipped": []}))
    out = tmp_path / "i.html"
    build(str(p), str(out), at(9, 30), runs={"morning": at(9, 7).isoformat()})
    html = out.read_text()
    assert "Morning research run" in html and "done 09:07" in html
    assert "Line-ups refresh" in html and "not run yet" in html and "due 13:30" in html
