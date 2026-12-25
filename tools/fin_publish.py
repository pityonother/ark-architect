"""Re-expand the grouped skin hosts for editable offline inspection in ARK Architect."""

import argparse
import json
from pathlib import Path
import ray_dock_publish as pub

OUT = pub.WORK / "output"
FIN = OUT / "fin"
NAMES = {"join": "霁月主厅与左翼", "arc": "单墩悬翼", "sail": "三墩帆翼"}


def read(path):
    return json.loads(path.read_bytes())


def visual(kind):
    folder = OUT / ("ray-fin-" + kind)
    part = read(folder / "source.json")[0]
    t = part["template"] = read(folder / "master.json")
    t["name"] = pub.TITLE
    t["description"] = (
        "左翼悬挑实验的分件外观稿，仅供工坊编辑。施工数据另存，需匹配实验主题。"
    )
    if kind != "sail":
        rows = t["entries"]
        if kind == "arc":
            rows.pop()
        layout = read(folder / "layout.json")
        ids = sorted(i for g in layout["groups"] for i in g["sourceIds"])
        assert ids == list(range(736, 1056))
        src = OUT / "manta/manta.json"
        assert pub.checksum(src) == layout["sha256"]
        meshes = read(src)["entries"]
        zones = read(src.with_name("zones.json"))["zones"]
        part["zones"] = part["zones"][: len(rows)] + [zones[i] for i in ids]
        for i in ids:
            mesh = meshes[i]
            mesh["loc"]["x"] -= layout["origin"][0]
            rows.append(mesh)
        part["ids"] = list(range(len(rows)))
        # Local frame for the scratch workshop round-trip, not a hammer delivery.
        for e in rows:
            e["loc"]["x"] += 3000
        part["offset"] = [-3000, 0, 0]
        t["snapOverrides"] = []
    target = FIN / (kind + "-visual.json")
    pub.dump(target, [part])
    return target, t["description"]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("kind", choices=NAMES)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    k = args.kind
    pub.TITLE = "白鳐 · " + NAMES[k] + " · 分件外观稿"
    pub.MODEL = "WhiteRay-Fin-" + k
    src, description = visual(k)
    pub.main(
        [
            str(src),
            "--out",
            str(args.out or FIN / ("preview-" + k)),
            "--size",
            "1672x910",
            "--verify-edit",
            "--angles",
            str(FIN / (k + "-views.json")),
        ],
        description=description,
    )
