from datetime import datetime, timedelta, timezone

from src.render import DEFAULT_MIN, render
from src.window import Window

UTC = timezone.utc
NOW = datetime(2026, 12, 24, 14, tzinfo=UTC)


def test_window_hours_parameter_defaults_to_24():
    assert Window.from_now(NOW).end - Window.from_now(NOW).start == timedelta(hours=24)
    assert Window.from_now(NOW, 82).end - Window.from_now(NOW, 82).start == timedelta(hours=82)


def _fx():
    return [{"sport": "football", "competition": "Premier League", "home": "A", "away": "B", "kickoff": NOW + timedelta(hours=30), "status": "scheduled",
             "sources": [], "models": [{"name": "Predicd", "kind": "statistical-model", "source": "p", "url": "u", "fetched_at": NOW,
                                        "probs": {"home": 40, "draw": 30, "away": 30}}]}]


def test_render_title_hours_and_show_all_restore_the_defaults():
    saved = dict(DEFAULT_MIN)
    html = render(_fx(), NOW, [], hours=82, title="Christmas 3-day preview", show_all=True)
    assert "Christmas 3-day preview" in html and "Next 82 hours" in html
    assert 'id="min-football" type="number" min="0" step="0.25" value="0"' in html
    assert DEFAULT_MIN == saved                                   # the module defaults are untouched afterwards
    daily = render(_fx(), NOW, [])
    assert "Next 24 hours" in daily and "Daily sports research" in daily and 'value="2"' in daily
