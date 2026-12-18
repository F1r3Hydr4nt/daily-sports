"""Planet Rugby (www.planetrugby.com) match predictions and previews for rugby fixtures.

Two kinds of article carry a prediction:
  * round articles ('PREM Rugby, round six: Predictions, teams, kick-off times ...', URC, Champions Cup, Nations Championship):
    per match a line 'Prediction: Bath by five', plus venue, kick-off, referee and (Prem) the announced line-ups;
  * single-match articles ('France v South Africa prediction: ...'): a long preview whose 'Prediction' section ends with a
    predicted scoreline ('France 33-24 South Africa.').
The predictions are the writers' own picks (kind human-pick), NOT a statistical model; the page says so. Articles are
found through the site's post sitemap (robots.txt allows it; the homepage is rendered client-side). Pure parsers, no network."""
import html as H
import re
from datetime import datetime, timedelta, timezone

from collect.football import same_team

SITEMAP = "https://www.planetrugby.com/planet-post-sitemap0.xml"
ARTICLE_MAX_AGE_DAYS = 4
MAX_ARTICLES = 14
PROSE_MAX = 7000

ROUND_SLUG = re.compile(r"/news/[a-z0-9-]*predictions-[a-z0-9-]*kick-off-times")
SINGLE_SLUG = re.compile(r"/news/[a-z0-9-]+-v-[a-z0-9-]+-prediction(?:-|$)")
WORDS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen "
    "nineteen".split())}
WORDS.update({"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50})


def number(s: str):
    """'12' -> 12, 'five' -> 5, 'twenty-two' -> 22, else None."""
    s = (s or "").strip().lower().rstrip(".")
    if s.isdigit():
        return int(s)
    if s in WORDS:
        return WORDS[s]
    parts = s.split("-")
    if len(parts) == 2 and parts[0] in WORDS and parts[1] in WORDS and WORDS[parts[0]] >= 20 and WORDS[parts[1]] < 10:
        return WORDS[parts[0]] + WORDS[parts[1]]
    return None


# ---- discovery ---------------------------------------------------------------------------------------------------

def sitemap_items(xml: str) -> list:
    """[(url, lastmod datetime UTC)] newest first."""
    out = []
    for loc, mod in re.findall(r"<loc>(?:<!\[CDATA\[)?([^<\]]+)(?:\]\]>)?</loc>\s*<lastmod>([^<]+)</lastmod>", xml):
        try:
            out.append((loc.strip(), datetime.fromisoformat(mod.replace("Z", "+00:00"))))
        except ValueError:
            continue
    return sorted(out, key=lambda x: x[1], reverse=True)


def candidate_urls(items: list, now: datetime) -> list:
    """Recent round-prediction and single-match-prediction articles; of a round article's re-issues (-2, -3 ...) only the newest."""
    seen_stems, out = set(), []
    for url, mod in items:
        if now - mod > timedelta(days=ARTICLE_MAX_AGE_DAYS):
            continue
        if ROUND_SLUG.search(url):
            stem = re.sub(r"-\d+$", "", url)
            if stem in seen_stems:
                continue
            seen_stems.add(stem)
        elif not SINGLE_SLUG.search(url):
            continue
        out.append(url)
    return out[:MAX_ARTICLES]


# ---- article text --------------------------------------------------------------------------------------------------

def article(html: str) -> dict:
    """{title, author, published, lines} from a Planet Rugby article page (lines = visible text of the article body)."""
    m = re.search(r"<article[^>]*ps-article-content[^>]*>(.*?)</article>", html, re.S)
    seg = m.group(1) if m else html
    t = re.sub(r"<(script|style|svg)[^>]*>.*?</\1>", "", seg, flags=re.S)
    t = re.sub(r"<br\s*/?>|</p>|</h\d>|</li>|</div>|</tr>", "\n", t)
    t = H.unescape(re.sub(r"<[^>]+>", "", t)).replace("\xa0", " ")
    lines = [re.sub(r"[ \t]+", " ", x).strip() for x in t.split("\n")]
    lines = [x for x in lines if x]
    title = ""
    tm = re.search(r"<meta property=\"og:title\" content=\"([^\"]+)\"", html)
    if tm:
        title = H.unescape(tm.group(1)).strip()
    pm = re.search(r"property=\"article:published_time\" content=\"([^\"]+)\"", html)
    am = re.search(r"<meta name=\"author\" content=\"([^\"]+)\"", html)
    return {"title": title, "author": H.unescape(am.group(1)) if am else "", "published": pm.group(1) if pm else "", "lines": lines}


# ---- parsers -------------------------------------------------------------------------------------------------------

HEADER = re.compile(r"^(?P<h>[^:.]{2,60}?) v (?P<a>[^:.]{2,60})$")
PICK = re.compile(r"^Prediction:\s*(?P<w>.+?)\s+by\s+(?P<n>[\w-]+)\s*(?:points?)?\.?$", re.I)
DRAW = re.compile(r"^Prediction:\s*(?:a\s+)?draw\b", re.I)
LINEUP = re.compile(r"^[^:]{2,40}: 15 ")
FIELDS = {"venue": "Venue:", "kickoff": "Kick-off:", "referee": "Referee:", "broadcast": ("How to watch:", "Live on:", "Broadcasters:")}


def _winner(text: str, home: str, away: str):
    if same_team(text, home) and not same_team(text, away):
        return "home"
    if same_team(text, away) and not same_team(text, home):
        return "away"
    return None


def _fields(block: list) -> dict:
    out = {}
    for line in block:
        for key, prefixes in FIELDS.items():
            for p in ((prefixes,) if isinstance(prefixes, str) else prefixes):
                if line.startswith(p) and key not in out:
                    out[key] = line[len(p):].strip()
    out["lineups"] = any(LINEUP.match(x) for x in block)
    return out


def parse_round(lines: list) -> list:
    """Matches of a round article: [{home, away, winner ('home'|'away'|'draw'|None), margin, pick_text, venue, kickoff, referee,
    broadcast, lineups, block}]. Only matches with a recognisable 'Prediction:' line are returned."""
    starts = []
    for i, line in enumerate(lines):
        m = HEADER.match(line)
        if not m or len(line) > 90:
            continue
        for j in (i + 1, i + 2):
            if j < len(lines) and (PICK.match(lines[j]) or DRAW.match(lines[j])):
                starts.append((i, j, m.group("h").strip(), m.group("a").strip()))
                break
    out = []
    for k, (i, j, home, away) in enumerate(starts):
        end = starts[k + 1][0] if k + 1 < len(starts) else len(lines)
        block = lines[j + 1:end]
        pm, margin, winner = PICK.match(lines[j]), None, None
        if pm:
            winner, margin = _winner(pm.group("w"), home, away), number(pm.group("n"))
            if winner is None or margin is None:
                continue
        else:
            winner, margin = "draw", 0
        out.append({"home": home, "away": away, "winner": winner, "margin": margin, "pick_text": lines[j].split(":", 1)[1].strip(),
                    **_fields(block), "block": block})
    return out


SCORE = re.compile(r"^(?P<a>[A-Z][A-Za-z.' ’&-]*?)\s+(?P<x>\d{1,3})-(?P<y>\d{1,3})\s+(?P<b>[A-Z][A-Za-z.' ’&-]*?)\.?\s*$")


def parse_single(title: str, lines: list):
    """A single-match prediction article -> {home, away, score:{home,away}, ...} or None when no scoreline can be read."""
    tm = re.match(r"^(?P<h>.+?) v (?P<a>.+?) prediction\b", title.strip(), re.I)
    if not tm:
        return None
    home, away = tm.group("h").strip(), tm.group("a").strip()
    try:
        i = next(n for n, x in enumerate(lines) if x.lower() == "prediction")
    except StopIteration:
        return None
    prose_lines = []
    for x in lines[i + 1:i + 6]:  # the prediction paragraphs run until the next short heading (e.g. 'The teams')
        if len(x) <= 60 or LINEUP.match(x):
            break
        prose_lines.append(x)
    para = " ".join(prose_lines)
    sm = SCORE.match(re.split(r"(?<=[.!?;])\s+", para.strip())[-1])  # the paragraph's last sentence is the scoreline
    if not sm:
        return None
    sides = {}
    for who, pts in ((sm.group("a"), int(sm.group("x"))), (sm.group("b"), int(sm.group("y")))):
        side = _winner(who.strip(), home, away)
        if side is None:
            return None
        sides[side] = pts
    if set(sides) != {"home", "away"} or sides["home"] == sides["away"] == 0:
        return None
    prose = "\n".join(x for x in lines if not LINEUP.match(x) and not x.startswith("Replacements:"))[:PROSE_MAX]
    return {"home": home, "away": away, "score": sides, **_fields(lines), "prose": prose}


# ---- attaching to fixtures -----------------------------------------------------------------------------------------

def _orient(f: dict, m: dict):
    if same_team(m["home"], f["home"]) and same_team(m["away"], f["away"]):
        return False
    if same_team(m["home"], f["away"]) and same_team(m["away"], f["home"]):
        return True
    return None


def _model(m: dict, swap: bool, url: str, fetched_at: str) -> dict:
    base = {"name": "Planet Rugby", "kind": "human-pick", "source": "planetrugby.com", "url": url, "fetched_at": fetched_at}
    flip = {"home": "away", "away": "home", "draw": "draw"}
    if "score" in m:
        sc = m["score"]
        return {**base, "score": {"home": sc["away"], "away": sc["home"]} if swap else dict(sc)}
    w = flip[m["winner"]] if swap else m["winner"]
    return {**base, "pick": {"winner": w, "margin": m["margin"]}}


def attach(fixtures: list, parsed: list, fetched_at: str):
    """parsed = [(url, article dict, match dict)]. Adds one Planet Rugby model + `rugby_preview` to each matching rugby fixture
    (a single-match article beats a round article). Returns (n attached, [unmatched 'A v B'], raw {key: record} for the synopsis step)."""
    raw, used = {}, set()
    for f in fixtures:
        if f.get("sport") != "rugby":
            continue
        best = None
        for idx, (url, art, m) in enumerate(parsed):
            swap = _orient(f, m)
            if swap is None:
                continue
            rank = (1 if "score" in m else 0, art.get("published", ""))
            if best is None or rank > best[0]:
                best = (rank, idx, swap, url, art, m)
        if not best:
            continue
        _, idx, swap, url, art, m = best
        used.add(idx)
        f["models"] = [x for x in f.get("models") or [] if x.get("name") != "Planet Rugby"] + [_model(m, swap, url, fetched_at)]
        pv = {"source": "planetrugby.com", "url": url, "title": art.get("title", ""), "author": art.get("author", ""),
              "published": art.get("published", ""), "kind": "single" if "score" in m else "round"}
        for k in ("venue", "kickoff", "referee", "broadcast"):
            if m.get(k):
                pv[k] = m[k]
        pv["lineups"] = bool(m.get("lineups"))
        f["rugby_preview"] = pv
        raw[f"{f['home']} v {f['away']}"] = {"competition": f.get("competition"), "url": url, "title": art.get("title", ""),
                                             "pick": m.get("pick_text") or m.get("score"), "swapped": swap,
                                             "text": m.get("prose") or "\n".join(m.get("block") or [])[:PROSE_MAX]}
    unmatched = [f"{m['home']} v {m['away']}" for i, (_, _, m) in enumerate(parsed) if i not in used]
    return len(raw), unmatched, raw


def synopsis_apply(fixtures: list, entries: dict) -> int:
    """entries = {'<home> v <away>': {'strengths': {'home','away'}, 'synopsis'}} written by Claude from the article text."""
    n = 0
    for f in fixtures:
        pv, e = f.get("rugby_preview"), entries.get(f"{f.get('home')} v {f.get('away')}")
        if not pv or not isinstance(e, dict):
            continue
        st = e.get("strengths") or {}
        pv["strengths"] = {k: " ".join(str(st[k]).split())[:500] for k in ("home", "away") if st.get(k)}
        if e.get("synopsis"):
            pv["synopsis"] = " ".join(str(e["synopsis"]).split())[:700]
        n += 1
    return n


def fetched_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def collect(fixtures: list, fetch, now: datetime, fetched_at: str):
    """Find Planet Rugby's recent prediction articles, parse them and attach them to the rugby fixtures.
    `fetch(url) -> (http_code, body)`. Returns (raw {fixture: article text for the synopsis step}, [skipped notes]). Never raises:
    a blocked site or a layout change is reported, and rugby keeps whatever models it had."""
    notes = []
    if not any(f.get("sport") == "rugby" for f in fixtures):
        return {}, ["planetrugby.com: no rugby fixtures in the window, nothing to look up"]
    code, xml = fetch(SITEMAP)
    if code != 200 or not xml:
        return {}, [f"planetrugby.com sitemap: HTTP {code or 'no response'}, no rugby predictions or previews"]
    urls = candidate_urls(sitemap_items(xml), now)
    if not urls:
        return {}, ["planetrugby.com: no recent prediction articles in the sitemap (layout change?), no rugby predictions"]
    parsed, failed = [], 0
    for url in urls:
        code, body = fetch(url)
        if code != 200 or not body:
            failed += 1
            continue
        art = article(body)
        if ROUND_SLUG.search(url):
            ms = parse_round(art["lines"])
        else:
            one = parse_single(art["title"], art["lines"])
            ms = [one] if one else []
        parsed += [(url, art, m) for m in ms]
    n, unmatched, raw = attach(fixtures, parsed, fetched_at)
    notes.append(f"planetrugby.com: {len(urls)} prediction articles read ({failed} failed), {len(parsed)} matches parsed, {n} attached to rugby fixtures"
                 + (f"; not matched to a fixture in the window: {', '.join(unmatched[:12])}" if unmatched else ""))
    return raw, notes
