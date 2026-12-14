"""V7: effect of zooming in (2x, 3x) on picking accuracy, tolerance 6 px, focus-first, averaged over 4 views."""
import json, pathlib, sys
import numpy as np
HERE = pathlib.Path(__file__).parent; sys.path.insert(0, str(HERE))
import evaluate as ev  # noqa: E402
from picking import Scene  # noqa: E402
res = {}
for name, fn in [("cabinet (20 parts)", ev.cabinet), ("bookshelf (34 parts)", ev.bookshelf)]:
    parts = ev.build(fn())
    for zoom in (1.0, 2.0, 3.0):
        acc = {k: [0, 0] for k in ("point", "segment", "face")}
        for cam in ev.cameras(parts, zoom).values():
            st, _ = ev.evaluate(Scene(parts, cam), 6, 4.5)
            for k in acc:
                acc[k][0] += st[k]["ok_ff"]; acc[k][1] += st[k]["n"]
        res[f"{name}|{zoom}"] = {k: (a / n if n else None, n) for k, (a, n) in acc.items()}
        print(name, zoom, {k: (round(v[0], 2) if v[0] is not None else None, v[1]) for k, v in res[f"{name}|{zoom}"].items()})
json.dump(res, open(HERE / "out/zoom.json", "w"), indent=1)
