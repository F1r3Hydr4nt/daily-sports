"""fixtures.json -> out/index.html. Usage: python3 -m src.build fixtures.json out/index.html"""
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from . import runs as run_log
from .dedupe import dedupe
from .render import render
from .schema import parse_fixture
from .validate import check, check_page
from .window import Window, filter_fixtures, filter_modelled


def _dt(s):
    return datetime.fromisoformat(s)


def _load(raw: dict) -> dict:
    f = dict(raw)
    f["kickoff"] = _dt(f["kickoff"])
    f["models"] = [{**m, "fetched_at": _dt(m["fetched_at"])} for m in f.get("models", [])]
    return parse_fixture(f)


def build(src: str, dest: str, now: datetime, models_only: bool = True, runs: dict = None, hours: int = 24, title: str = None, show_all: bool = False) -> dict:
    data = json.loads(Path(src).read_text())
    fixtures = dedupe([_load(f) for f in data["fixtures"]])
    window = Window.from_now(now, hours)
    fixtures = filter_fixtures(fixtures, window)
    hidden = 0
    if models_only:
        shown = filter_modelled(fixtures)
        hidden, fixtures = len(fixtures) - len(shown), shown
    report = check(fixtures, window)
    html = render(fixtures, now=now, skipped=data.get("skipped", []), errors=report["errors"], hidden=hidden, runs=runs, hours=hours, title=title, show_all=show_all)
    page_errors = check_page(html, {f["sport"] for f in fixtures})
    if page_errors:
        report = {"ok": False, "errors": report["errors"] + page_errors}
        html = render(fixtures, now=now, skipped=data.get("skipped", []), errors=report["errors"], hidden=hidden, hours=hours, title=title, show_all=show_all)
    Path(dest).parent.mkdir(parents=True, exist_ok=True)
    Path(dest).write_text(html)
    return {**report, "count": len(fixtures), "hidden": hidden}


if __name__ == "__main__":
    n = datetime.now(ZoneInfo("Europe/Dublin"))
    args = sys.argv[3:]   # optional: --hours N --title "text" (special previews); the daily page passes neither
    hours = int(args[args.index("--hours") + 1]) if "--hours" in args else 24
    title = args[args.index("--title") + 1] if "--title" in args else None
    r = build(sys.argv[1], sys.argv[2], n, runs=run_log.load(n) if hours == 24 else None, hours=hours, title=title, show_all="--all" in args)
    print(json.dumps(r))
    sys.exit(0 if r["ok"] else 1)
