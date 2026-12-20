"""Flashscore preview vs Predicd: does Flashscore's chosen market back Predicd's most likely result?"""


def predicd_top(fixture):
    """'home' | 'draw' | 'away' for Predicd's most likely outcome, or None when there is no Predicd model or a tie."""
    for m in fixture.get("models") or []:
        p = m.get("probs")
        if m.get("name") == "Predicd" and p and "draw" in p:
            best = max(p.values())
            tops = [k for k, v in p.items() if v == best]
            return tops[0] if len(tops) == 1 else None
    return None


def star(fixture) -> bool:
    """True when Flashscore's pick names outcomes (a result, double chance or win-by handicap) that include Predicd's top outcome."""
    pick = (fixture.get("preview") or {}).get("pick") or {}
    covers, top = pick.get("covers"), predicd_top(fixture)
    return bool(covers and top and top in covers)


RUGBY_SOURCES = ("Planet Rugby", "Rugby4Cast", "Vibrez Rugby")


def rugby_agree_names(fixture):
    """Names of the rugby sources that agree: 2+ of Planet Rugby, Rugby4Cast and Vibrez Rugby, every one of them favouring the same side."""
    from .score import _lean
    leans = {m.get("name"): _lean(m) for m in fixture.get("models") or [] if m.get("name") in RUGBY_SOURCES}
    if len(leans) >= 2 and None not in leans.values() and len(set(leans.values())) == 1:
        return sorted(leans, key=RUGBY_SOURCES.index)
    return []


def rugby_agree(fixture):
    """'home' | 'away' when at least two rugby sources (Planet Rugby, Rugby4Cast, Vibrez Rugby) all favour the same side, else None
    (the rugby counterpart of the football STAR, user request 2026-12-19; Vibrez added 2026-12-20). A draw or any disagreement is not a star."""
    from .score import _lean
    names = rugby_agree_names(fixture)
    if not names:
        return None
    return next(_lean(m) for m in fixture["models"] if m.get("name") == names[0])
