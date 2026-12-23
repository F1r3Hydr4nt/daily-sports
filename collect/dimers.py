"""Dimers (www.dimers.com) NBA, NHL and NFL predictions: win probability and, when published, a projected final score per game
(user requests 2026-12-23: NBA first, then NHL and NFL as a SECOND model beside Odds Shark).

Dimers describes its picks as a machine-learning model; kind statistical-model, labelled 'Dimers'. robots.txt allows crawling.
The pages are server-rendered: the list page `/nba/predictions` carries a JSON-LD SportsEvent per game (url, start, home/away
nickname) and each game page carries the 'Predicted score' box and a Moneyline table whose `<meter aria-label="X win probability">`
is Dimers' win probability. The same pages also show bookmaker lines, spreads and odds: NEVER read or show any of those
(tests assert the model only carries probs + score)."""
import json
import re
from datetime import datetime, timezone

BASE = "https://www.dimers.com"
SPORTS = ("nba", "nhl", "nfl")


def list_url(sport: str) -> str:
    return f"{BASE}/{sport}/predictions"


LIST_URL = list_url("nba")
LD = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)
SCORE_BOX = re.compile(r'Predicted score</span>.*?<b class="match-scoreboard__score">(\d+)</b>.*?<b class="match-scoreboard__score">(\d+)</b>', re.S)
TEAMS = re.compile(r'class="match-scoreboard__team">.*?<strong>([^<]+)</strong>', re.S)
MONEYLINE = re.compile(r'<section class="match-market" data-market="moneyline".*?</section>', re.S)
METER = re.compile(r'<meter [^>]*value="([\d.]+)"[^>]*aria-label="([^"]+?) win probability"')


def _iso(s: str):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)


def parse_list(html: str) -> list:
    """[{url, home, away, start}] from the page's JSON-LD SportsEvent entries (nicknames, e.g. 'Lakers')."""
    out, seen = [], set()
    for m in LD.finditer(html or ""):
        try:
            data = json.loads(m.group(1))
        except ValueError:
            continue
        for e in data if isinstance(data, list) else [data]:
            if not isinstance(e, dict) or e.get("@type") != "SportsEvent":
                continue
            try:
                url = e["url"]
                home, away = e["homeTeam"]["name"], e["awayTeam"]["name"]
                start = _iso(e["startDate"])
            except (KeyError, TypeError, ValueError):
                continue
            if url not in seen:
                seen.add(url)
                out.append({"url": url, "home": home, "away": away, "start": start})
    return out


def parse_game(html: str, home: str, away: str):
    """{home_pct, away_pct, home_score, away_score} for one game page, or None unless both win % were found in the moneyline section.
    `home`/`away` are the nicknames from the list page. The score is None when Dimers has not published one yet (the 'Predicted score'
    box appears only a day or so before the game; far-off NHL/NFL games show 'vs.'). The scoreboard lists the AWAY team first."""
    html = html or ""
    ml = MONEYLINE.search(html)
    if not ml:
        return None
    pct = {n.strip(): float(v) for v, n in METER.findall(ml.group(0))}
    if home not in pct or away not in pct or not 0 <= pct[home] <= 100 or not 0 <= pct[away] <= 100:
        return None
    out = {"home_pct": pct[home], "away_pct": pct[away], "home_score": None, "away_score": None}
    sc, names = SCORE_BOX.search(html), TEAMS.findall(html)
    if sc and len(names) >= 2:
        by_name = {names[0].strip(): int(sc.group(1)), names[1].strip(): int(sc.group(2))}
        if home in by_name and away in by_name and (by_name[home] or by_name[away]):
            out["home_score"], out["away_score"] = by_name[home], by_name[away]
    return out


def _same(espn_name: str, nick: str) -> bool:
    e, n = re.sub(r"[^a-z0-9 ]", "", espn_name.lower()), re.sub(r"[^a-z0-9 ]", "", nick.lower())
    return bool(n) and (e == n or e.endswith(" " + n))


def attach(fixtures: list, games: list, fetched_at, sport: str = "nba") -> int:
    """Attach a Dimers model to `sport` fixtures whose home and away nicknames match (and kick-off within 6 h). Returns the count.
    The model carries win probabilities, plus a projected score when Dimers published one."""
    n = 0
    for f in fixtures:
        if f.get("sport") != sport or any(m.get("name") == "Dimers" for m in f.get("models", [])):
            continue
        for g in games:
            if not g.get("result") or not (_same(f["home"], g["home"]) and _same(f["away"], g["away"])):
                continue
            if abs((g["start"] - f["kickoff"]).total_seconds()) > 6 * 3600:
                continue
            r = g["result"]
            model = {"name": "Dimers", "kind": "statistical-model", "source": "dimers.com", "url": g["url"], "fetched_at": fetched_at,
                     "probs": {"home": r["home_pct"], "away": r["away_pct"]}}
            if r.get("home_score") is not None and r.get("away_score") is not None:
                model["score"] = {"home": r["home_score"], "away": r["away_score"]}
            f.setdefault("models", []).append(model)
            n += 1
            break
    return n


def collect(fixtures: list, fetch, fetched_at, window, sports=SPORTS) -> list:
    """For each sport: read the list page, then the game page of every game that starts inside the window. fetch(url) -> (code, body).
    Never raises; returns notes for the run's skipped list."""
    notes = []
    now, end = window
    for sport in sports:
        label = sport.upper()
        try:
            code, body = fetch(list_url(sport))
            if code != 200 or not body:
                notes.append(f"dimers.com {label}: HTTP {code or 'no response'}, no Dimers {label} model")
                continue
            games = parse_list(body)
            todo = [g for g in games if now <= g["start"] < end]
            bad = 0
            for g in todo:
                code, page = fetch(g["url"])
                g["result"] = parse_game(page, g["home"], g["away"]) if code == 200 and page else None
                bad += g["result"] is None
            n = attach(fixtures, todo, fetched_at, sport)
            have = sum(1 for f in fixtures if f.get("sport") == sport)
            scores = sum(1 for g in todo if g.get("result") and g["result"].get("home_score") is not None)
            notes.append(f"dimers.com {label}: {len(games)} games listed, {len(todo)} inside the window, {n} attached to {have} ESPN {label} fixtures"
                         f" ({scores} with a projected score)" + (f"; {bad} game pages unreadable (layout change?)" if bad else ""))
        except Exception as exc:  # a layout change must never stop the daily run
            notes.append(f"dimers.com {label}: failed ({type(exc).__name__}: {exc}), no Dimers {label} model")
    return notes
