"""Rugby4Cast (Sports4Cast) predictions: win probabilities and predicted scores for the Top 14, Prem, URC and others.
Its 'Weekend Predictions' post (rugby4cast.substack.com, posted Fridays ~07:00 Irish time) shows them as IMAGES, one per league,
so the daily run (a) downloads the images (`collect()`), (b) Claude READS them and transcribes every match into
`rugby4cast/YYYY-MM-DD.json`, (c) `python3 -m collect.rugby4cast fixtures.json rugby4cast/YYYY-MM-DD.json` attaches them as the model
'Rugby4Cast' (kind statistical-model: its own description is 'our machine learning algorithm'; it is not verified to be a neural network).
Only probabilities and scores are read: never odds or its betting-insight pages."""
import json
import re
import sys
from datetime import datetime, timedelta, timezone

from collect.football import same_team

ARCHIVE = "https://rugby4cast.substack.com/api/v1/archive?limit=12"
MAX_AGE_DAYS = 4
MAX_IMAGES = 12


def latest_post(archive_text: str, now: datetime):
    """The newest 'Weekend Predictions' post no older than MAX_AGE_DAYS: {url, title, published} or None."""
    try:
        posts = json.loads(archive_text)
        posts = posts.get("posts", posts) if isinstance(posts, dict) else posts
    except ValueError:
        return None
    best = None
    for p in posts if isinstance(posts, list) else []:
        slug, when = p.get("slug") or "", p.get("post_date") or ""
        if not slug.startswith("weekend-predictions") or not when:
            continue
        try:
            dt = datetime.fromisoformat(when.replace("Z", "+00:00"))
        except ValueError:
            continue
        if now - dt > timedelta(days=MAX_AGE_DAYS) or dt > now + timedelta(hours=1):
            continue
        if best is None or dt > best[0]:
            best = (dt, {"url": f"https://rugby4cast.substack.com/p/{slug}", "title": p.get("title", ""), "published": when})
    return best[1] if best else None


def image_urls(html: str) -> list:
    """The post's prediction images (840 px wide PNG tables), in page order, as downloadable URLs."""
    out = []
    for src in re.findall(r'<img[^>]*src="([^"]+)"', html or ""):
        if "substack-post-media" in src and src.endswith(".png") or ("substack-post-media" in src and "_840x" in src):
            if "_840x" in src or "_841x" in src:
                out.append(src)
    return list(dict.fromkeys(out))[:MAX_IMAGES]


def _orient(f: dict, m: dict):
    if same_team(m["home"], f["home"]) and same_team(m["away"], f["away"]):
        return False
    if same_team(m["home"], f["away"]) and same_team(m["away"], f["home"]):
        return True
    return None


def attach(fixtures: list, matches: list, url: str, fetched_at: str):
    """matches = [{home, away, home_score, away_score, home_pct, away_pct}] transcribed from the images. Returns (n attached, [unmatched])."""
    n, unmatched = 0, []
    for m in matches:
        hit = None
        for f in fixtures:
            if f.get("sport") == "rugby":
                sw = _orient(f, m)
                if sw is not None:
                    hit = (f, sw)
                    break
        if not hit:
            unmatched.append(f"{m['home']} v {m['away']}")
            continue
        f, sw = hit
        hs, as_, hp, ap = m["home_score"], m["away_score"], m["home_pct"], m["away_pct"]
        if sw:
            hs, as_, hp, ap = as_, hs, ap, hp
        model = {"name": "Rugby4Cast", "kind": "statistical-model", "source": "rugby4cast.substack.com", "url": url, "fetched_at": fetched_at,
                 "probs": {"home": float(hp), "away": float(ap)}, "score": {"home": int(hs), "away": int(as_)}}
        f["models"] = [x for x in f.get("models") or [] if x.get("name") != "Rugby4Cast"] + [model]
        n += 1
    return n, unmatched


def collect(fixtures: list, fetch, download, now: datetime, outdir: str):
    """Download the latest Rugby4Cast prediction images to outdir for Claude to read. `fetch(url) -> (code, body)`,
    `download(url, path) -> bool`. Returns (post dict or None, [saved paths], [skipped notes]); never raises."""
    if not any(f.get("sport") == "rugby" for f in fixtures):
        return None, [], []
    try:
        code, body = fetch(ARCHIVE)
        if code != 200:
            return None, [], [f"rugby4cast.substack.com: archive HTTP {code or 'no response'}, no Rugby4Cast predictions"]
        post = latest_post(body, now)
        if not post:
            return None, [], ["rugby4cast.substack.com: no 'Weekend Predictions' post in the last 4 days"]
        code, html = fetch(post["url"])
        if code != 200:
            return post, [], [f"rugby4cast.substack.com: post HTTP {code or 'no response'}"]
        saved = []
        for i, u in enumerate(image_urls(html), 1):
            path = f"{outdir}/{i:02d}.png"
            if download(u, path):
                saved.append(path)
        return post, saved, [f"rugby4cast.substack.com: post '{post['title']}' ({post['published'][:10]}), {len(saved)} prediction images saved to {outdir} (read them and write rugby4cast/YYYY-MM-DD.json, prompt step 3f)"]
    except Exception as e:  # noqa: BLE001 - a layout change must not stop the daily run
        return None, [], [f"rugby4cast.substack.com: failed ({type(e).__name__}: {e}), not used"]


if __name__ == "__main__":
    path, rpath = sys.argv[1], sys.argv[2]
    data = json.load(open(path))
    r = json.load(open(rpath))
    n, un = attach(data["fixtures"], r["matches"], r["source_url"], datetime.now(timezone.utc).isoformat())
    json.dump(data, open(path, "w"), indent=1)
    print(f"Rugby4Cast: attached to {n} of {len(r['matches'])} transcribed matches" + (f"; no fixture for: {', '.join(un)}" if un else ""))
