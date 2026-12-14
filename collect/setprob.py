"""Parse setprobability.pages.dev (SetProb: statistical tennis win probabilities).
The server-rendered page lists today's ATP matches in <div id="ssr-matches">; WTA/Challenger and 'Tomorrow'
load via JavaScript and are not collected here."""
import html as H
import re
import unicodedata
from datetime import datetime

URL = "https://setprobability.pages.dev/"
API = "https://setprobability.pages.dev/api/fixtures?date={date}&tour={tour}"   # the site's own endpoint (what its page loads)
TOURS = ("atp", "wta", "atp-challenger", "wta-challenger")
TOUR_LABEL = {"atp": "ATP", "wta": "WTA", "atp-challenger": "ATP Challenger", "wta-challenger": "WTA Challenger"}
CARD = re.compile(r'<div class="ssr-tourn">([^<]*)</div>\s*<div class="ssr-players">([^<]*?) vs ([^<]*)</div>\s*'
                  r'<div class="ssr-pick">Prediction: ([^<]*?) to win \((\d+)% probability\)</div>')


def parse(page: str) -> list:
    out = []
    for m in CARD.finditer(page):
        t, a, b, w, p = (H.unescape(x).strip() for x in m.groups())
        if w not in (a, b) or not 0 < int(p) < 100:
            continue
        out.append({"tournament": t, "a": a, "b": b, "winner": w, "prob": int(p)})
    return out


def surname(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    parts = re.findall(r"[a-z']+", s)
    return parts[-1] if parts else ""


def _rank(v):
    return v if isinstance(v, int) and not isinstance(v, bool) and v > 0 else None


def rank_table(rank_home, rank_away, existing=None) -> dict:
    """fixture['table'] entries: world ranking from SetProb (a tournament seed already on the fixture is kept in the tooltip)."""
    t = dict(existing or {})
    for side, n in (("home", rank_home), ("away", rank_away)):
        if n:
            seed = (t.get(side) or {}).get("pos") if (t.get(side) or {}).get("short") == "seed" else None
            t[side] = {"pos": n, "league": "World ranking" + (f", tournament seed {seed}" if seed else ""), "short": "WR", "labelled": True}
    return t


def parse_api(rows) -> list:
    """Rows from /api/fixtures. Only the predicted winner and its probability are read: the feed also carries
    betting-market odds fields, which this project never collects."""
    out = []
    if not isinstance(rows, list):
        return out
    for r in rows:
        try:
            a, b, w, p = r["p1_name"], r["p2_name"], r["predicted_winner"], r["confidence"]
        except (KeyError, TypeError):
            continue
        if not (a and b) or w not in (a, b) or not isinstance(p, (int, float)) or not 0 < p < 100:
            continue
        try:
            t = datetime.fromisoformat(r["match_time"])
        except (KeyError, TypeError, ValueError):
            t = None
        out.append({"tournament": r.get("tournament") or "", "a": a, "b": b, "winner": w, "prob": int(p), "tour": r.get("tour") or "", "factors": r.get("prob_factors") or {}, "time": t,
                    "rank_a": _rank(r.get("p1_rank")), "rank_b": _rank(r.get("p2_rank"))})
    return out


def tokens(name: str) -> list:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.findall(r"[a-z']+", s)


def same_player(x: str, y: str) -> bool:
    """Same surname, tolerating double surnames written in full by one source and shortened by the other
    ('Irene Burillo' / 'Irene Burillo Escorihuela'); first names alone never match."""
    tx, ty = tokens(x), tokens(y)
    return bool(tx and ty) and (tx[-1] in ty[1:] or ty[-1] in tx[1:] or tx[-1] == ty[-1])


def home_factors(factors, home_is_a: bool) -> dict:
    """SetProb's per-factor win % ([player a, player b]) as the home player's % for each factor."""
    out = {}
    for k, v in (factors or {}).items():
        if isinstance(v, (list, tuple)) and len(v) == 2 and all(isinstance(x, (int, float)) for x in v):
            out[k] = int(v[0] if home_is_a else v[1])
    return out
