from datetime import datetime, timezone

from collect import espn

W = (datetime(2026, 12, 16, 9, tzinfo=timezone.utc), datetime(2026, 12, 17, 9, tzinfo=timezone.utc))
MMA = {"20261216": [{"date": "2026-12-16T20:00Z", "name": "Fight Night", "status": {"state": "pre"}}]}


def test_mma_reads_old_and_new_shape_and_tolerates_missing():
    assert espn.mma({"events": MMA}, "u", W)[0]["competition"] == "Fight Night"
    assert espn.mma({"schedule": {"events": MMA}}, "u", W)[0]["competition"] == "Fight Night"
    assert espn.mma({"schedule": {}}, "u", W) == []
    assert espn.mma({}, "u", W) == []


def test_golf_reads_new_shape_and_tolerates_missing():
    ev = [{"name": "Open", "status": "in", "startDate": "2026-12-15T08:00Z", "endDate": "2026-12-18T08:00Z", "date": "Dec 15-18", "locations": []}]
    assert espn.golf({"schedule": {"events": ev}}, "u", W)[0]["home"] == "Open"
    assert espn.golf({"schedule": {}}, "u", W) == []


def test_team_events_reads_nested_schedule_shape():
    ev = {"20261216": [{"id": "1", "date": "2026-12-16T20:00Z", "status": {"state": "pre"}, "completed": False,
                         "competitors": [{"isHome": True, "displayName": "A"}, {"isHome": False, "displayName": "B"}]}]}
    for content in ({"events": ev}, {"schedule": {"events": ev}}):
        out = espn.team_events(content, "nhl", "NHL", "u", W)
        assert out and out[0]["home"] == "A"
    assert espn.team_events({}, "nhl", "NHL", "u", W) == []
    assert espn._events({}) is None


def test_rugby_league_table_positions_follow_row_order():
    from collect import espn
    content = {"standings": {"leagueName": "United Rugby Championship", "groups": {"groups": [{"name": "URC", "standings": [
        {"team": {"displayName": "Leinster"}}, {"team": {"displayName": "Glasgow Warriors"}}]}]}}}
    t = espn.league_table(content, "United Rugby Championship")
    assert t["Leinster"]["pos"] == 1 and t["Glasgow Warriors"]["pos"] == 2 and "table" in t["Leinster"]["league"]
    assert espn.league_table({}, "x") == {}
    fx = [{"sport": "rugby", "home": "Leinster", "away": "Glasgow Warriors"}, {"sport": "nhl", "home": "Leinster", "away": "X"}]
    assert espn.attach_seeds(fx, t, "rugby") == 1 and "table" not in fx[1]
