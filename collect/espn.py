"""ESPN pages embed their data as JSON in window['__espnfitt__']."""
import json
import re
from datetime import datetime, timedelta, timezone

FITT = re.compile(r"window\['__espnfitt__'\]\s*=\s*(\{.*?\});</script>", re.S)
TEAM_LEAGUES = {  # path -> (sport, label)
    "nhl": ("nhl", "NHL"), "nfl": ("nfl", "NFL"), "nba": ("nba", "NBA"), "wnba": ("wnba", "WNBA"), "mlb": ("mlb", "MLB"),
    "college-football": ("ncaa", "NCAA Football"),
    "mens-college-basketball": ("ncaa", "NCAA Men's Basketball"),
    "womens-college-basketball": ("ncaa", "NCAA Women's Basketball"),
}


def extract(page: str):
    m = FITT.search(page)
    return json.loads(m.group(1))["page"]["content"] if m else None


def _t(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%dT%H:%MZ").replace(tzinfo=timezone.utc)


def _status(state: str, start: datetime, now: datetime) -> str:
    return "live" if state == "in" or start < now else "scheduled"


def venue_info(e: dict, country: bool = True):
    """ESPN's own venue for an event: {name, city, country} (empty parts left out), or None. Rugby pages call it 'vnue' and
    their address 'state' is not a reliable country, so rugby passes country=False."""
    v = e.get("venue") or e.get("vnue")
    if not isinstance(v, dict):
        return None
    addr = v.get("address") if isinstance(v.get("address"), dict) else {}
    info = {"name": v.get("fullName"), "city": addr.get("city"), "country": addr.get("country") if country else None}
    info = {k: x for k, x in info.items() if isinstance(x, str) and x.strip()}
    return info or None


def team_events(content: dict, sport: str, label: str, url: str, window) -> list:
    now, end = window
    out, seen = [], set()
    for events in (_events(content) or {}).values():
        for e in events:
            t = _t(e["date"])
            state = (e.get("status") or {}).get("state", "")
            if e.get("completed") or state == "post" or e["id"] in seen or not (now - timedelta(hours=4) <= t < end):
                continue
            home = next(c for c in e["competitors"] if c.get("isHome"))
            away = next(c for c in e["competitors"] if not c.get("isHome"))
            seen.add(e["id"])
            fx = {"sport": sport, "competition": label, "home": home["displayName"], "away": away["displayName"],
                  "kickoff": t, "status": _status(state, t, now), "sources": [url], "models": []}
            ven = venue_info(e)
            if ven:
                fx["venue"] = ven
            if e.get("neutralSite") is True:  # ESPN's own flag: not played at either team's home ground
                fx["neutral"] = True
            if sport == "ncaa":  # ESPN's poll rank on the schedule row (AP Top 25 / CFP; 99 = unranked)
                table = {}
                for side, c in (("home", home), ("away", away)):
                    n = c.get("rank")
                    if isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= 25:
                        table[side] = {"pos": n, "league": "ESPN poll rank (AP Top 25 / CFP)", "short": "rank", "labelled": True}
                if table:
                    fx["table"] = table
            out.append(fx)
    return out


def tennis(content: dict, url: str, window) -> list:
    now, end = window
    sb = content["scoreboard"]
    where = {cid: (t["name"], g["name"]) for t in (sb.get("tournaments") or []) for g in t["groupings"] for cid in g["competitionIds"]}
    out = []
    for cid, c in (sb.get("competitions") or {}).items():
        t = _t(c["date"])
        state = c["status"]["state"]
        names = [x.get("nm") for x in c["competitors"]]
        if state == "post" or len(names) < 2 or None in names or not (now - timedelta(hours=3) <= t < end):
            continue
        tour, grp = where.get(cid, ("Tennis", ""))
        fx = {"sport": "tennis", "competition": f"{tour} - {grp} {c.get('note', '')}".strip(" -"),
              "home": names[0], "away": names[1], "kickoff": t, "status": _status(state, t, now), "sources": [url], "models": []}
        table = {}
        for side, comp in zip(("home", "away"), c["competitors"]):  # ESPN's 'rnk' is the player's tournament seed
            n = comp.get("rnk")
            if isinstance(n, int) and n > 0:
                table[side] = {"pos": n, "league": "Tournament seed", "short": "seed", "labelled": True}
        if table:
            fx["table"] = table
        out.append(fx)
    return out


def playoff_seeds(content: dict) -> dict:
    """{team displayName: {pos, league, short, labelled}} from an ESPN NHL/NFL standings page (conference playoff seed)."""
    st = (content or {}).get("standings") or {}
    groups = st.get("groups") or {}
    idx = ((groups.get("headers") or {}).get("playoffseed") or {}).get("i")
    out = {}
    if idx is None:
        return out
    for conf in groups.get("groups") or []:
        for div in conf.get("children") or [conf]:
            for row in div.get("standings") or []:
                stats = row.get("stats") or []
                try:
                    n = int(stats[idx])
                except (IndexError, ValueError, TypeError):
                    continue
                out[row["team"]["displayName"]] = {"pos": n, "league": f"{conf.get('name', '').strip()} playoff seed",
                                                    "short": "seed", "labelled": True}
    return out


def league_table(content: dict, name: str = "") -> dict:
    """{team displayName: {pos, league, short, labelled}} from an ESPN rugby standings page: the team's current LEAGUE TABLE place
    (row order of the page's table; rugby has no playoff-seed column). One entry per team of the first group only (the league table)."""
    st = (content or {}).get("standings") or {}
    groups = (st.get("groups") or {}).get("groups") or []
    if not groups:
        return {}
    label = name or st.get("leagueName") or groups[0].get("name") or "League"
    out = {}
    for pos, row in enumerate(groups[0].get("standings") or [], 1):
        team = (row.get("team") or {}).get("displayName")
        if team:
            out[team] = {"pos": pos, "league": f"{label} table", "short": "", "labelled": False}
    return out


def attach_seeds(fixtures: list, seeds: dict, sport: str) -> int:
    """Set fixture['table'] for the given sport from {team: seed}; returns fixtures that got one."""
    n = 0
    for f in fixtures:
        if f.get("sport") != sport:
            continue
        t = {side: seeds[f[side]] for side in ("home", "away") if f.get(side) in seeds}
        if t:
            f["table"] = t
            n += 1
    return n


def rugby(content: dict, url: str, window) -> list:
    now, end = window
    out = []
    for lg in content["scoreboard"].get("gmsByLeague", []):
        for e in lg["evts"]:
            t = _t(e["date"])
            state = (e.get("status") or {}).get("state", "") if isinstance(e.get("status"), dict) else ""
            if e.get("completed") or state == "post" or not (now - timedelta(hours=3) <= t < end):
                continue
            home = next(c for c in e["competitors"] if c.get("isHome"))
            away = next(c for c in e["competitors"] if not c.get("isHome"))
            fx = {"sport": "rugby", "competition": lg["league"]["name"], "home": home["displayName"],
                  "away": away["displayName"], "kickoff": t, "status": _status(state, t, now), "sources": [url], "models": []}
            ven = venue_info(e, country=False)
            if ven:
                fx["venue"] = ven
            out.append(fx)
    return out


def _events(content: dict):
    """ESPN moved the schedule pages' events under content['schedule'] (Dec 2026); accept both shapes."""
    ev = content.get("events")
    if ev is None:
        ev = (content.get("schedule") or {}).get("events")
    return ev  # None when the page has neither shape (callers say so rather than silently returning nothing)


def mma(content: dict, url: str, window) -> list:
    now, end = window
    out = []
    for events in (_events(content) or {}).values():
        for e in events:
            t = _t(e["date"])
            if e["status"]["state"] != "post" and now <= t < end:
                out.append({"sport": "mma", "competition": e["name"], "home": e["name"], "away": "Event card",
                            "kickoff": t, "status": "scheduled", "sources": [url], "models": []})
    return out


def golf(content: dict, url: str, window) -> list:
    now, end = window
    out = []
    for e in (_events(content) or []):
        if e["status"] == "in" and e["startDate"] <= end.strftime("%Y-%m-%dT%H:%MZ") and e["endDate"] >= now.strftime("%Y-%m-%dT%H:%MZ"):
            venue = e["locations"][0]["venue"]["fullName"] if e.get("locations") else ""
            out.append({"sport": "golf", "competition": f"Tournament in progress, {e['date']}, {venue}".strip(", "),
                        "home": e["name"], "away": "Field", "kickoff": _t(e["startDate"]), "status": "live", "sources": [url], "models": []})
    return out
