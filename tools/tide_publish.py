"""Re-expand the matched meshes and light arrays in a separately editable workshop copy."""

from pathlib import Path
import argparse
from copy import deepcopy
import json

import ray_dock_publish as pub

BASE = pub.WORK / "output"
D = BASE / "ray-tide"
NAME = "WhiteRay-Lingbo"
TITLE = "白鳐 · 凌波"
NOTE = "凌波双翼和尾桥的外观分件工程。用于编辑和预览，实建请使用单独的两锤试验配方。"


def read(file):
    return json.loads(file.read_bytes())


def visual(trial):
    first = read(BASE / "manta/manta.json")["entries"]
    labels = read(BASE / "manta/zones.json")["zones"]
    mapdata = read(trial / "tide.json")
    source = read(trial / "source.json")
    names = [v for s in source for v in s["zones"]]
    master = read(trial / "master.json")
    groups = {g["host"]: g for g in mapdata["groups"] + mapdata["lighting"]}
    assert len(groups) == len(mapdata["groups"]) + len(mapdata["lighting"])
    chunks = []
    for offset in [[0, 0, 0], [-3900, 0, 0], [3900, 0, 0], [0, -5100, 0]]:
        t = {k: v for k, v in master.items() if k != "entries"}
        t.update(name=TITLE + " · 分件", description=NOTE, snapOverrides=[], entries=[])
        chunks.append(dict(offset=offset, zones=[], template=t, ids=[]))
    refs = []
    for i, (v, title) in enumerate(zip(master["entries"], names, strict=True)):
        items = [(v, title, None)]
        if i in groups:
            group = groups[i]
            items = (
                [(first[j], labels[j], j) for j in group["sourceIds"]]
                if group["sourceIds"]
                else [(m, title, None) for m in group["items"]]
            )
        for item, name, orig in items:
            e = deepcopy(item)
            if orig is not None:
                e["loc"]["z"] += groups[i].get("shift", [0, 0, 0])[2]
            x, y = e["loc"]["x"], e["loc"]["y"]
            c = chunks[3 if y < -2200 else 1 if x < -1350 else 2 if x > 1350 else 0]
            for k, off in zip("xyz", c["offset"]):
                if off:
                    e["loc"][k] = round(e["loc"][k] - off, 6)
            c["template"]["entries"].append(e)
            c["ids"].append(len(refs))
            c["zones"].append(name)
            refs.append([len(refs) + 1, i, orig, name])
    path = D / (trial.name + "-visual.json")
    pub.dump(path, chunks)
    pub.table(
        D / (trial.name + "-ids.csv"),
        ["工坊序号", "实建编号（从 0 起）", "初稿编号（从 0 起）", "分区"],
        refs,
    )
    return path


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("trial", type=Path)
    cli.add_argument("--out", type=Path)
    cli.add_argument("--views", default="angles")
    cli.add_argument("--data-only", action="store_true")
    a = cli.parse_args()
    pub.TITLE, pub.MODEL = TITLE, NAME
    args = [
        str(visual(a.trial)),
        "--out",
        str(a.out or D / ("preview-" + a.trial.name)),
        "--angles",
        str(D / (a.views + ".json")),
        "--size",
        "1920x1046",
    ]
    pub.main(
        args + (["--no-photos"] if a.data_only else ["--verify-edit"]), description=NOTE
    )


if __name__ == "__main__":
    main()
