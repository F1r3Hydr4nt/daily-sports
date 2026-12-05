"""The day's scheduled runs and whether each has happened.  The page shows this so a stale page is obvious.
Usage after a run: python3 -m src.runs mark morning|lineups   (records the time in runs/YYYY-MM-DD.json)"""
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

DUB = ZoneInfo("Europe/Dublin")
# key, due time (Europe/Dublin), label.  Keep in step with the scheduled tasks and prompts/daily-research.md.
SCHEDULE = [("morning", "09:00", "Morning research run"), ("lineups", "13:30", "Line-ups refresh (cup ties)")]
OVERDUE_AFTER = timedelta(minutes=45)


def status(done: dict, now: datetime) -> list:
    """[{key, label, due, state: done|pending|overdue, done_at 'HH:MM' or None}] for the day of `now`."""
    now = now.astimezone(DUB)
    out = []
    for key, due, label in SCHEDULE:
        h, m = map(int, due.split(":"))
        when = now.replace(hour=h, minute=m, second=0, microsecond=0)
        t = done.get(key)
        if t:
            state, at = "done", datetime.fromisoformat(t).astimezone(DUB).strftime("%H:%M")
        else:
            state, at = ("overdue" if now >= when + OVERDUE_AFTER else "pending"), None
        out.append({"key": key, "label": label, "due": due, "state": state, "done_at": at})
    return out


def path_for(now: datetime) -> str:
    return f"runs/{now.astimezone(DUB):%Y-%m-%d}.json"


def load(now: datetime, path: str = None) -> dict:
    p = Path(path or path_for(now))
    return json.loads(p.read_text()) if p.exists() else {}


def mark(key: str, now: datetime, path: str = None) -> dict:
    if key not in {k for k, _, _ in SCHEDULE}:
        raise ValueError(f"unknown run {key!r}")
    p = Path(path or path_for(now))
    data = load(now, str(p))
    data[key] = now.astimezone(DUB).isoformat()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=1))
    return data


if __name__ == "__main__":
    n = datetime.now(DUB)
    print(json.dumps(mark(sys.argv[2], n)) if sys.argv[1] == "mark" else json.dumps(status(load(n), n)))
