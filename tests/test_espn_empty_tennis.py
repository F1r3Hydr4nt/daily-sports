from datetime import datetime, timedelta, timezone

from collect import espn


def test_tennis_scoreboard_without_competitions_is_empty():
    now = datetime(2026, 12, 6, 9, tzinfo=timezone.utc)
    assert espn.tennis({"scoreboard": {}}, "u", (now, now + timedelta(hours=24))) == []
