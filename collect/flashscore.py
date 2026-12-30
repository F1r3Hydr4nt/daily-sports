"""Flashscore (www.flashscore.com): the day's football feed (the one its own page loads), and the written match
previews, which end in a 'Betting Analysis' paragraph naming the market Flashscore's writer picked.
We read the pick's market and selection only (no prices or odds), keep the quote short, and record the author."""
import html as H
import re
from datetime import datetime, timezone

FEED = "https://www.flashscore.com/x/feed/f_1_{day}_0_en_1"       # day 0 = today (UTC), 1 = tomorrow
FSIGN = "SW9D1eZo"                                                  # header the site's own page sends with the feed
MATCH_URL = "https://www.flashscore.com/match/{id}/"
# US sports (user request 2026-12-30): same day feed with another sport id; ESPN sport -> (feed sport id, competition label prefix).
# The previews are AI stats previews (Current Form, Head-to-Head, Key Players, Injury Report, Key Numbers, Betting Insights, no author).
US_FEEDS = {"nba": (3, "USA: NBA"), "nhl": (4, "USA: NHL"), "nfl": (5, "USA: NFL")}
US_FEED_URL = "https://www.flashscore.com/x/feed/f_{sport_id}_{day}_0_en_1"
# 'Betting Insights' quotes bookmaker-derived figures (totals, implied odds): never kept, so it cannot reach a synopsis or the page.
DROP_SECTIONS = ("Betting Insights", "Betting Analysis")


def parse_feed(text: str) -> list:
    out, comp = [], ""
    for rec in (text or "").split("¬~"):
        d = dict(f.split("÷", 1) for f in rec.split("¬") if "÷" in f)
        if "ZA" in d:
            comp = d["ZA"]
        if "AA" in d and "AE" in d and "AF" in d and d.get("AD", "").isdigit():
            out.append({"id": d["AA"], "home": d["AE"], "away": d["AF"], "competition": comp,
                        "kickoff": datetime.fromtimestamp(int(d["AD"]), tz=timezone.utc)})
    return out


def _text(fragment: str) -> str:
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", fragment, flags=re.S)
    t = re.sub(r"</p>", "\n", t)
    t = H.unescape(re.sub(r"<[^>]+>", "", t))
    return " ".join(" ".join(line.split()) for line in t.split("\n") if line.strip())


def parse_preview(page: str):
    i = (page or "").find('id="eventPreview"')
    if i < 0:
        return None
    seg = page[page.rfind("<", 0, i):]
    end = seg.find("</article>")
    seg = seg[:end] if end > 0 else seg[:20000]
    parts = re.split(r"<h2[^>]*>(.*?)</h2>", seg, flags=re.S)
    intro = _text(parts[0])
    sections, author = {}, ""
    for title, body in zip(parts[1::2], parts[2::2]):
        t = _text(body)
        m = re.search(r"Author:\s*(.+?)\s*$", t)
        if m:
            author, t = m.group(1).strip(), t[:m.start()].strip()
        sections[_text(title)] = t
    if not sections and not intro:
        return None
    m = re.search(r"Author:\s*([^\n]+)", intro)
    if m and not author:
        author, intro = m.group(1).strip(), intro[:m.start()].strip()
    return {"intro": intro, "sections": sections, "author": author, "betting": sections.get("Betting Analysis", "")}


def _name_re(name: str) -> str:
    return re.escape(name.strip())


def _side(sentence: str, home: str, away: str):
    """'home' or 'away' for the first of the two team names found in the sentence."""
    best = None
    for side, name in (("home", home), ("away", away)):
        toks = [name] + [t for t in re.findall(r"[\w'’\-]{5,}", name)]
        for t in toks:
            m = re.search(r"\b" + _name_re(t) + r"\b", sentence, re.I)
            if m and (best is None or m.start() < best[0]):
                best = (m.start(), side, name)
                break
    return (best[1], best[2]) if best else (None, None)


def _last_side(sentence: str, home: str, away: str):
    """Like _side but the LAST of the two team names in the sentence (the one a pick is 'backing')."""
    best = None
    for side, name in (("home", home), ("away", away)):
        toks = [name] + [t for t in re.findall(r"[\w'’\-]{5,}", name)]
        for t in toks:
            for m in re.finditer(r"\b" + _name_re(t) + r"\b", sentence, re.I):
                if best is None or m.start() > best[0]:
                    best = (m.start(), side, name)
    return (best[1], best[2]) if best else (None, None)


def parse_pick(text: str, home: str, away: str) -> dict:
    """{'market','selection','covers','text'}; covers lists the outcomes ('home','draw','away') the pick wins on, or None."""
    text = " ".join((text or "").split())
    home, away = (re.sub(r"\.(?=\s|$)", "", n) for n in (home, away))   # 'Dep. A Coruna' would split sentences
    for full in (home, away):  # writers shorten 'Bosnia-Herzegovina' to 'Bosnia'
        m0 = re.match(r"([A-Za-z]{4,})\s*[-&]", full)
        if m0:
            text = re.sub(rf"\b{re.escape(m0.group(1))}\b(?!\s*[-&])", full, text)
    for full, other in ((home, away), (away, home)):  # 'Athletic' for 'Athletic Bilbao', 'Bayern' for 'Bayern Munich', 'City'
        parts = full.split()
        first = parts[0].rstrip(".") if parts else ""
        if len(parts) >= 2 and len(first) >= 3 and other.lower()[:3] != first.lower()[:3]:
            rest = re.escape(" ".join(parts[1:]))
            tail = r"\w*" if len(first) >= 4 else r"[a-z]{3,}"
            text = re.sub(rf"\b{re.escape(first)}{tail}\b(?!\s+{rest})(?![-&])", full, text)
            for n in range(max(5, len(first) - 3), len(first)):  # 'Hamburg' for 'Hamburger SV'
                if other.lower()[:3] != first[:n].lower()[:3]:
                    text = re.sub(rf"\b{re.escape(first[:n])}\b(?!\s+{rest})(?![-&])", full, text)
        last = parts[-1] if parts else ""
        if len(parts) >= 2 and len(last) >= 4 and last.lower() not in other.lower().split():
            text = re.sub(rf"(?<!{re.escape(' '.join(parts[:-1]))} )\b{re.escape(last)}\b", full, text)
    text = re.sub(r"\bthe (?:hosts|home side|home team)\b", home, text, flags=re.I)
    text = re.sub(r"\bthe (?:visitors|away side|away team|visiting side)\b", away, text, flags=re.I)
    names = f"{_name_re(home)}|{_name_re(away)}|draw"
    for sentence in re.split(r"(?<=[a-z\)\.’'])\.\s+(?=[A-Z])", text):
        s = sentence.strip()
        low = s.lower()
        m = re.search(rf"\b((?:{names})\s*(?:/|\bor\b)\s*(?:{names}))\b", s, re.I)
        if "double chance" in low or re.search(r"\b(1x|x2)\b", low):
            sel, covers = None, None
            if m:
                sel = re.sub(r"\s*/\s*", "/", m.group(1))
                covers = []
                for part in re.split(r"/|\bor\b", sel, flags=re.I):
                    part = part.strip()
                    covers.append("draw" if part.lower() == "draw" else "home" if part.lower() == home.lower() else "away")
            elif re.search(r"\b1x\b", low):
                sel, covers = "1X", ["home", "draw"]
            elif re.search(r"\bx2\b", low):
                sel, covers = "X2", ["draw", "away"]
            return {"market": "Double chance", "selection": sel or "", "covers": covers, "text": s[:400]}
        hm = re.search(r"([+-]\d+(?:\.\d+)?)\s*(?:in\s+the\s+)?(?:goal\s+|asian\s+)?handicap|handicap\s*(?:of\s*)?([+-]\d+(?:\.\d+)?)", s, re.I)
        if hm:
            h = hm.group(1) or hm.group(2)
            side, nm = _last_side(s[:hm.start()] or s, home, away)
            covers = [side] if side and float(h) < 0 else None
            return {"market": f"Handicap {h}", "selection": f"{nm} {h}" if nm else h, "covers": covers, "text": s[:400]}
        tn0 = rf"({_name_re(home)}|{_name_re(away)})"
        def _side0(n):
            return "home" if n.lower() == home.lower() else "away"
        hw = re.search(rf"\b{tn0}\s+to\s+be\s+winning\s+at\s+half-?time\s+and\s+full-?time", s, re.I)
        if hw:
            nm_ = hw.group(1)
            return {"market": "Half-time/full-time", "selection": f"{nm_}/{nm_}", "covers": [_side0(nm_)], "text": s[:400]}
        wb = re.search(rf"\b{tn0}\s+to\s+win\s+both\s+halves", s, re.I)
        if wb:
            return {"market": "Win both halves", "selection": f"{wb.group(1)} to win both halves", "covers": [_side0(wb.group(1))], "text": s[:400]}
        wbt = re.search(rf"\b{tn0}\s+to\s+win\s+and\s+both\s+teams\s+to\s+score", s, re.I)
        if wbt:
            return {"market": "Win + Both teams to score", "selection": f"{wbt.group(1)} to win and BTTS", "covers": [_side0(wbt.group(1))], "text": s[:400]}
        wcs = re.search(rf"\b{tn0}\s+win\s+with\s+a\s+clean\s+sheet", s, re.I)
        if wcs:
            return {"market": "Win to nil", "selection": f"{wcs.group(1)} win to nil", "covers": [_side0(wcs.group(1))], "text": s[:400]}
        wsc = re.search(rf"\b{tn0}\s+to\s+win\s+and\s+score\s+(\d)\+?\s+goals", s, re.I)
        if wsc:
            return {"market": f"Win + {wsc.group(2)}+ goals", "selection": f"{wsc.group(1)} to win and score {wsc.group(2)}+", "covers": [_side0(wsc.group(1))], "text": s[:400]}
        wmg = re.search(rf"\b{tn0}\s+to\s+win\s+and\s+score\s+multiple\s+goals", s, re.I)
        if wmg:
            return {"market": "Win + 2+ goals", "selection": f"{wmg.group(1)} to win and score 2+", "covers": [_side0(wmg.group(1))], "text": s[:400]}
        tt = re.search(rf"\b{tn0}\s+to\s+score\s+(over|under)\s+(\d+(?:\.\d+)?)\s+goals", s, re.I)
        if tt:
            lab = f"{tt.group(1)} {tt.group(2).lower()} {tt.group(3)} goals"
            return {"market": f"{lab} (team total)", "selection": lab, "covers": None, "text": s[:400]}
        sfw = re.search(rf"\b{tn0}\s+to\s+score\s+first\s+and\s+win", s, re.I)
        if sfw:
            return {"market": "To score first and win", "selection": f"{sfw.group(1)} to score first and win", "covers": [_side0(sfw.group(1))], "text": s[:400]}
        if re.search(r"both\s+teams\s+to\s+score\s+and\s+draw|draw\s+and\s+both\s+teams\s+to\s+score", low):
            return {"market": "Draw + Both teams to score", "selection": "", "covers": ["draw"], "text": s[:400]}
        if re.search(r"\bhalf-?time\s+draw\b", low):
            return {"market": "Half-time draw", "selection": "", "covers": None, "text": s[:400]}
        if re.search(r"second\s+half\s+to\s+be\s+the\s+highest-scoring\s+half|second\s+half\s+(?:as\s+)?the\s+highest-scoring", low):
            return {"market": "Highest-scoring half: second", "selection": "", "covers": None, "text": s[:400]}
        cw = re.search(rf"\bbacking\s+({_name_re(home)}|{_name_re(away)})\s+to\s+win\s+(\d)-(\d)\b", s, re.I)
        if cw:
            side = "home" if cw.group(1).lower() == home.lower() else "away"
            return {"market": f"Correct score {cw.group(2)}-{cw.group(3)}", "selection": f"{cw.group(1)} {cw.group(2)}-{cw.group(3)}",
                    "covers": [side], "text": s[:400]}
        cs = re.search(r"\b(\d)-(\d)\s+(home|away)\s+win\b", s, re.I)
        if cs:
            side = "home" if cs.group(3).lower() == "home" else "away"
            nm = home if side == "home" else away
            return {"market": f"Correct score {cs.group(1)}-{cs.group(2)}", "selection": f"{nm} {cs.group(1)}-{cs.group(2)}",
                    "covers": [side], "text": s[:400]}
        if re.search(r"goalless\s+first[- ]half|first[- ]half\s+(?:to be\s+)?goalless|0-0\s+at\s+half-?time", low):
            return {"market": "Goalless first half", "selection": "", "covers": None, "text": s[:400]}
        btts_no = re.search(r"against\s+both\s+teams\s+to\s+score|both\s+teams\s+not\s+to\s+score|\bbtts\s*[-:]?\s*no\b|no\s+btts", low)
        if btts_no:
            return {"market": "Both teams not to score", "selection": "", "covers": None, "text": s[:400]}
        draw = re.search(r"\b(?:backing|back|another|a|the)\s+draw\b(?!\s+no\s+bet)|penchant\s+for\s+drawing|\bbacking\s+(?:what\s+would\s+be\s+)?an?\s+(?:\w+\s+){0,2}draw\b", low)
        if draw and not re.search(r"draw\s+no\s+bet|double chance", low):
            if "both teams to score" in low or re.search(r"\bbtts\b", low):
                return {"market": "Draw + Both teams to score", "selection": "", "covers": ["draw"], "text": s[:400]}
            return {"market": "Match result", "selection": "Draw", "covers": ["draw"], "text": s[:400]}
        rm = re.search(r"\b(home|away)\s+win\b", s, re.I)
        if rm:
            side = "home" if rm.group(1).lower() == "home" else "away"
            gm = re.search(r"\b(over|under)\s+(\d+(?:\.\d+)?)\s*goals?", s, re.I)
            if gm:
                return {"market": f"{rm.group(1).capitalize()} win + {gm.group(1).capitalize()} {gm.group(2)} goals",
                        "selection": "", "covers": [side], "text": s[:400]}
            return {"market": "Match result", "selection": f"{home if side == 'home' else away} to win", "covers": [side], "text": s[:400]}
        om = re.search(r"\b(over|under)\s+(\d+(?:\.\d+)?)\s*(?:goals?|\b)", s, re.I)
        if om and ("goal" in low or "total" in low):
            return {"market": f"{om.group(1).capitalize()} {om.group(2)} goals", "selection": "", "covers": None, "text": s[:400]}
        if "both teams to score" in low or re.search(r"\bbtts\b", low):
            return {"market": "Both teams to score", "selection": "", "covers": None, "text": s[:400]}
        tn = rf"({_name_re(home)}|{_name_re(away)})"
        def side_of(name):
            return "home" if name.lower() == home.lower() else "away"
        mm = re.search(rf"\b{tn}\s+to\s+win\s+by\b", s, re.I)
        if mm:
            return {"market": "Winning margin", "selection": re.split(r"\s+(?:could|should|would|might|may|looks?|seems?|is|are)\b|[,;.]", s[mm.start():], 1)[0][:80].rstrip(" .,;"), "covers": [side_of(mm.group(1))], "text": s[:400]}
        sw = re.search(r"\b(home|away)\s+side\s+to\s+win\s+(?:to\s+nil|without\s+conceding|and\s+keep\s+a\s+clean\s+sheet)", s, re.I)
        if sw:
            side = sw.group(1).lower()
            return {"market": "Win to nil", "selection": f"{home if side == 'home' else away} win to nil", "covers": [side], "text": s[:400]}
        nm = re.search(rf"\b{tn}\s+(?:clean[- ]sheet\s+win|win\s+to\s+nil|to\s+win\s+to\s+nil|to\s+win\s+without\s+conceding|to\s+win\s+and\s+keep\s+a\s+clean\s+sheet|to\s+win\s+with\s+a\s+clean\s+sheet)", s, re.I)
        if nm:
            side = side_of(nm.group(1))
            return {"market": "Win to nil", "selection": f"{home if side == 'home' else away} win to nil", "covers": [side], "text": s[:400]}
        h1 = re.search(rf"\b{tn}\s+to\s+win\s+the\s+(?:first|1st)\s+half\b", s, re.I)
        if h1 and not re.search(r"win\s+both\s+halves|half-?time\s*/\s*full-?time", s, re.I):
            side = side_of(h1.group(1))
            nm_ = home if side == "home" else away
            return {"market": "First-half win", "selection": f"{nm_} to win the first half", "covers": None, "text": s[:400]}
        hm2 = re.search(rf"\b{tn}\s+to\s+lead\s+at\s+(both\s+)?half-?time(\s+and\s+full-?time)?", s, re.I)
        if hm2:
            side = side_of(hm2.group(1))
            nm_ = home if side == "home" else away
            if hm2.group(2):
                return {"market": "Half-time/full-time", "selection": f"{nm_} to lead at half-time and full-time",
                        "covers": [side], "text": s[:400]}
            return {"market": "Half-time lead", "selection": f"{nm_} to lead at half-time", "covers": None, "text": s[:400]}
        hf = re.search(rf"\b({_name_re(home)}|{_name_re(away)})\s*/\s*({_name_re(home)}|{_name_re(away)})\b[^.]*half-?time\s*/\s*full-?time", s, re.I)
        if hf and hf.group(1).lower() == hf.group(2).lower():
            side = "home" if hf.group(1).lower() == home.lower() else "away"
            nm_ = home if side == "home" else away
            return {"market": "Half-time/full-time", "selection": f"{nm_}/{nm_}", "covers": [side], "text": s[:400]}
        h1 = re.search(rf"\bbacking\s+{tn}\s+in\s+the\s+half-?time\s*/\s*full-?time", s, re.I)
        if h1:
            side = side_of(h1.group(1))
            nm_ = home if side == "home" else away
            return {"market": "Half-time/full-time", "selection": f"{nm_}/{nm_}", "covers": [side], "text": s[:400]}
        eg = re.search(r"\bgoal\s+(?:inside|in|within)\s+the\s+(?:opening|first)\s+(\d+)\s+minutes", s, re.I)
        if eg:
            return {"market": f"Goal in first {eg.group(1)} minutes", "selection": "", "covers": None, "text": s[:400]}
        wm = re.search(rf"\b({_name_re(home)}|{_name_re(away)})\s+(?:to win|to beat|win\b|victory)", s, re.I)
        if wm and not re.search(r"to win by", low):
            side = "home" if wm.group(1).lower() == home.lower() else "away"
            return {"market": "Match result", "selection": f"{home if side == 'home' else away} to win",
                    "covers": [side], "text": s[:400]}
    return {"market": None, "selection": "", "covers": None, "text": text[:400]}


def us_preview(parsed: dict | None) -> dict | None:
    """A US-sports preview for storage: the same parse, minus the bookmaker-derived sections, and no pick (there is no writer's market)."""
    if not parsed:
        return None
    secs = {k: v for k, v in parsed["sections"].items() if not any(k.startswith(d) for d in DROP_SECTIONS)}
    return {"intro": parsed["intro"], "sections": secs, "author": parsed.get("author", "")}
