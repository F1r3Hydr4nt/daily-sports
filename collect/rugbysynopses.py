"""Attach Claude's synopses of the Planet Rugby previews to rugby fixtures.
Usage: python3 -m collect.rugbysynopses fixtures.json rugby/YYYY-MM-DD.json
The file maps "<home> v <away>" (as the fixtures name them) -> {"strengths": {"home", "away"}, "synopsis"}, written from
out/rugby_raw.json (the Planet Rugby article text) only: no facts that are not in the article, no bookmaker figures."""
import json
import sys

from collect.planetrugby import synopsis_apply

if __name__ == "__main__":
    path, spath = sys.argv[1], sys.argv[2]
    data = json.load(open(path))
    n = synopsis_apply(data["fixtures"], json.load(open(spath)))
    json.dump(data, open(path, "w"), indent=1)
    total = sum(1 for f in data["fixtures"] if f.get("rugby_preview"))
    print(f"rugby synopses attached to {n} of {total} Planet Rugby previews")
