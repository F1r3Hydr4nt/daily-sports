"""Vibrez Rugby (vibrez-rugby.com, French): Top 14 'Analyse des statistiques et pronostics' articles, one per match, posted a few
days before each round: home/away statistics and a closing 'Notre pronostic' paragraph that leans to a side or calls it close.
robots.txt allows normal crawling. `collect()` finds the newest Top 14 articles and matches them to French Top 14 fixtures; the
article text goes to gitignored out/vibrez_raw.json. Claude reads it each day (prompt step 3g) and writes vibrez/YYYY-MM-DD.json:
{"<home> v <away>": {"lean": "home"|"away"|"none", "strengths": {...}, "synopsis": "..."}}; `apply()` attaches it. A lean becomes a
model 'Vibrez Rugby' (kind human-pick, pick winner with margin None: the site gives no score or margin); 'none' = a preview only.
Only the editorial text is read: never odds or bookmaker content."""
import html as htmllib
import json
import re
import sys
from datetime import datetime, timedelta, timezone

from collect.football import same_team

BASE = "https://vibrez-rugby.com"
LISTING = f"{BASE}/rugby/pronostic-rugby/?competition=top-14"
MAX_AGE_DAYS = 6
MAX_ARTICLES = 10
PROSE_MAX = 3500
# Vibrez's short club names -> the names ESPN uses for the same clubs
NAMES = {"toulouse": "stade toulousain", "stade francais": "stade francais paris", "montpellier": "montpellier herault",
         "clermont": "clermont auvergne", "castres": "castres olympique", "bordeaux begles": "bordeaux begles"}


def _norm(name: str) -> str:
    n = re.sub(r"[^a-z0-9 ]", " ", htmllib.unescape(name).lower().replace("è", "e").replace("ç", "c").replace("é", "e").replace("â", "a"))
    n = " ".join(n.split())
    return NAMES.get(n, n)


def article_links(listing_html: str) -> list:
    out = re.findall(r'href="(https://vibrez-rugby\.com/[a-z0-9-]+-analyse-des-statistiques-et-pronostics[a-z0-9-]*/)"', listing_html or "")
    return list(dict.fromkeys(out))[:MAX_ARTICLES]


def article(page: str):
    """{title, home, away, published, text} for one analysis article, or None when it is not a 'A – B: Analyse...' page."""
    m = re.search(r"<title>(.*?)</title>", page or "", re.S)
    if not m:
        return None
    title = htmllib.unescape(m.group(1)).strip()
    t = re.match(r"(.+?)\s+[-–—]\s+(.+?):\s*Analyse", title)
    if not t:
        return None
    pub = re.search(r'datePublished"?:\s*"([^"]+)"', page)
    body = re.search(r"<article.*?</article>|<main.*?</main>", page, re.S)
    b = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", body.group(0) if body else page, flags=re.S)
    lines = [l.strip() for l in htmllib.unescape(re.sub(r"<[^>]+>", "\n", b)).split("\n") if l.strip()]
    text = "\n".join(lines)
    i, j = text.find("Publié le"), text.find("Articles les plus populaires")
    text = text[i if i >= 0 else 0: j if j > 0 else len(text)]
    return {"title": title, "home": t.group(1).strip(), "away": t.group(2).strip(), "published": pub.group(1) if pub else "",
            "text": text[:PROSE_MAX]}


def _orient(f: dict, a: dict):
    h, w = _norm(a["home"]), _norm(a["away"])
    if same_team(h, f["home"]) and same_team(w, f["away"]):
        return False
    if same_team(h, f["away"]) and same_team(w, f["home"]):
        return True
    return None


def attach_articles(fixtures: list, arts: list):
    """Match parsed (url, article) pairs to French Top 14 fixtures. Returns (n matched, [unmatched titles], raw {key: record})."""
    raw, n, unmatched = {}, 0, []
    for url, a in arts:
        hit = next((f for f in fixtures if f.get("sport") == "rugby" and "top 14" in (f.get("competition") or "").lower()
                    and _orient(f, a) is not None), None)
        if not hit:
            unmatched.append(f"{a['home']} v {a['away']}")
            continue
        key = f"{hit['home']} v {hit['away']}"
        swap = _orient(hit, a)
        hit["vibrez_preview"] = {"source": "vibrez-rugby.com", "url": url, "title": a["title"], "published": a["published"]}
        raw[key] = {"url": url, "title": a["title"], "published": a["published"], "article_home": a["home"], "article_away": a["away"],
                    "swapped": swap, "text": a["text"]}
        n += 1
    return n, unmatched, raw


def apply(fixtures: list, entries: dict, fetched_at: str) -> int:
    n = 0
    for f in fixtures:
        pv, e = f.get("vibrez_preview"), entries.get(f"{f.get('home')} v {f.get('away')}")
        if not pv or not isinstance(e, dict):
            continue
        st = e.get("strengths") or {}
        pv["strengths"] = {k: " ".join(str(st[k]).split())[:500] for k in ("home", "away") if st.get(k)}
        if e.get("synopsis"):
            pv["synopsis"] = " ".join(str(e["synopsis"]).split())[:700]
        lean = e.get("lean")
        f["models"] = [m for m in f.get("models") or [] if m.get("name") != "Vibrez Rugby"]
        if lean in ("home", "away"):
            f["models"].append({"name": "Vibrez Rugby", "kind": "human-pick", "source": "vibrez-rugby.com", "url": pv["url"],
                                "fetched_at": fetched_at, "pick": {"winner": lean, "margin": None}})
        n += 1
    return n


def collect(fixtures: list, fetch, now: datetime):
    """Find Vibrez's recent Top 14 analysis articles and attach them to the Top 14 fixtures. `fetch(url) -> (code, body)`.
    Returns (raw, [skipped notes]); never raises."""
    if not any(f.get("sport") == "rugby" and "top 14" in (f.get("competition") or "").lower() for f in fixtures):
        return {}, []
    try:
        code, body = fetch(LISTING)
        if code != 200:
            return {}, [f"vibrez-rugby.com: listing HTTP {code or 'no response'}, no Vibrez previews"]
        arts, failed = [], 0
        for url in article_links(body):
            c, page = fetch(url)
            a = article(page) if c == 200 else None
            if not a:
                failed += 1
                continue
            try:
                when = datetime.fromisoformat(a["published"].replace("Z", "+00:00"))
                if when.tzinfo and now - when > timedelta(days=MAX_AGE_DAYS):
                    continue
            except ValueError:
                pass
            arts.append((url, a))
        n, un, raw = attach_articles(fixtures, arts)
        return raw, [f"vibrez-rugby.com: {len(arts)} recent Top 14 articles read ({failed} failed), {n} attached to fixtures"
                     + (f"; not matched: {', '.join(un[:8])}" if un else "")]
    except Exception as e:  # noqa: BLE001
        return {}, [f"vibrez-rugby.com: failed ({type(e).__name__}: {e}), not used"]


if __name__ == "__main__":
    path, epath = sys.argv[1], sys.argv[2]
    data = json.load(open(path))
    n = apply(data["fixtures"], json.load(open(epath)), datetime.now(timezone.utc).isoformat())
    json.dump(data, open(path, "w"), indent=1)
    print(f"Vibrez Rugby: {n} of {sum(1 for f in data['fixtures'] if f.get('vibrez_preview'))} previews filled")
