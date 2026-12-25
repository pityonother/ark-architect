"""Check both connections between the main hall and the bridge, plus the stairs."""

# ruff: noqa: F821
import builtins
import json

t = builtins.rayTrial
assert (
    t.folder.parent == folder and t.world == world and t.payload["state"] == "complete"
)
d = t.folder


def run_extra(probe, routes):
    (d / (probe + "-paths.json")).write_text(
        json.dumps(dict(routes=routes)), encoding="utf8"
    )
    ns = dict(tide_probe=probe, world=world, folder=folder, u=u)
    exec(
        compile((module / "tide_walk.py").read_text("utf8"), "tide_walk.py", "exec"), ns
    )
    return ns["RESULT"]


a = run_extra(
    "link",
    [
        dict(
            id=n,
            points=[
                [0, -1500, 950],
                [x * 310, -1140, 950],
                [x * 555, -620, 950],
                [x * 555, 270, 950],
            ],
        )
        for n, x in [("西厅", -1), ("东厅", 1)]
    ],
)
b = run_extra(
    "steps",
    [
        dict(
            id="梯道",
            points=[[-320, -8820, 100], [-320, -7950, 970], [-331, -7800, 950]],
        )
    ],
)
RESULT = [a, b]
