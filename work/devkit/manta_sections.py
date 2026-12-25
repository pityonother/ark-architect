"""Re-centre intact portions for separate reach tests; no added supports."""

import json
from pathlib import Path
from copy import deepcopy

BASE = Path(__file__).resolve().parents[1] / "output/manta-pie"


def plan(base=BASE):
    def read(p):
        return json.loads(p.read_bytes())

    source = read(base / "unified.json")
    regions = {
        "run1": (0, 0),
        "west": (-2400, 0),
        "east": (2400, 0),
        "jetty": (0, -4350),
        "lower": (0, 0),
        "deck": (0, 0),
    }
    coverage = set()
    for name, (x, y) in regions.items():
        t = deepcopy(source)
        ids = []
        for i, e in enumerate(t["entries"]):
            loc = e["loc"]
            if abs(loc["x"] - x) > 4500 or abs(loc["y"] - y) > 4500:
                continue
            if (
                name == "west"
                and loc["x"] > 780
                or name == "east"
                and loc["x"] < -780
                or name == "jetty"
                and loc["y"] > 0
            ):
                continue
            ids.append(i)
            loc["x"] = round(loc["x"] - x, 4)
            loc["y"] = round(loc["y"] - y, 4)
            if name == "lower" and 21 <= i < 81:
                loc["z"] -= 10
            if name == "deck" and loc["z"] > 0:
                loc["z"] = round(loc["z"] - 10, 4)
        if name not in ("lower", "deck"):
            coverage.update(ids)
        f = base / "plans"
        f.mkdir(exist_ok=True)
        (f / (name + ".json")).write_text(
            json.dumps(t, ensure_ascii=False), encoding="utf8"
        )
        (f / (name + "-ids.json")).write_text(json.dumps(ids))
        print(name, len(ids), len(coverage))
    assert coverage == set(range(1982))
    # Static pose coupons: retain real structure, dye, VRT and BSE from each selected row.
    # A separately anchored support alignment lets the built-in completion menu finish.
    for fixture in ["scale", "aligned", "roof", "boxes"]:
        t = deepcopy(source)
        ids = []

        def put(i, x, y, z, pitch=0, yaw=0):
            e = t["entries"][i]
            e.update(loc=dict(x=x, y=y, z=z), rot=dict(pitch=pitch, yaw=yaw, roll=0))
            ids.append(i)

        for j in range(5):
            y = (j - 2) * 300
            put(j, 0, y, 0)
            put(5 + j, 300, y, 0)
            if fixture != "boxes":
                put(24 + 3 * j, -150, y, 200, 0, 180)
                put(
                    [740, 546, 517, 558, 1286][j],
                    0,
                    y,
                    350,
                    0,
                    180 if fixture != "scale" else 0,
                )
            if fixture != "roof":
                put([1392, 1440, 1581, 1743, 1857][j], 300, y, 50, 90)
        (f / (fixture + ".json")).write_text(
            json.dumps(t, ensure_ascii=False), encoding="utf8"
        )
        (f / (fixture + "-ids.json")).write_text(json.dumps(ids))
        print(fixture, ids)


if __name__ == "__main__":
    plan()
