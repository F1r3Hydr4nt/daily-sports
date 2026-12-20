from datetime import datetime

STATUSES = {"scheduled", "live", "finished"}
KINDS = {"official-feed", "statistical-model", "ai-model", "human-pick"}
MODEL_FIELDS = ("name", "kind", "source", "url", "fetched_at")


def _aware(dt):
    return isinstance(dt, datetime) and dt.tzinfo is not None


def parse_fixture(d: dict) -> dict:
    for k in ("sport", "home", "away", "kickoff", "status"):
        if k not in d:
            raise ValueError(f"missing {k}")
    if not _aware(d["kickoff"]):
        raise ValueError("kickoff must be timezone-aware")
    if d["status"] not in STATUSES:
        raise ValueError(f"bad status {d['status']}")
    for m in d.get("models", []):
        for k in MODEL_FIELDS:
            if k not in m:
                raise ValueError(f"model missing {k}")
        if m["kind"] not in KINDS:
            raise ValueError(f"bad model kind {m['kind']}")
        if not _aware(m["fetched_at"]):
            raise ValueError("fetched_at must be timezone-aware")
        if not m.get("probs") and not m.get("score") and not m.get("pick"):
            raise ValueError("model needs probs, score or pick")
        if m.get("pick"):  # a writer's 'X by N' pick (e.g. Planet Rugby): winner plus a points margin
            pk = m["pick"]
            if pk.get("winner") not in ("home", "away", "draw") or ("margin" not in pk or (pk["margin"] is not None and (not isinstance(pk.get("margin"), int) or pk["margin"] < 0))):
                raise ValueError("pick needs a winner (home/away/draw) and a non-negative integer margin (or None for a lean with no margin)")
        if m.get("probs") and any(not 0 <= v <= 100 for v in m["probs"].values()):
            raise ValueError("probabilities must be within 0..100")
        if m.get("score"):
            sc = m["score"]
            if set(sc) != {"home", "away"} or any(v < 0 for v in sc.values()) or not any(sc.values()):
                raise ValueError("score must be non-negative home/away and not 0.00 (unpublished)")
    return d
