"""Compare final live actors to the geometry, local origins and VRTs that belong to each hammer."""

import sys
import json
import csv
import subprocess
from pathlib import Path
import manta_bse as geo
from verdict import compare


def check(folder):
    source = geo.read(folder / "source.json")
    job = geo.read(folder / "job.json")
    scene = geo.read(folder / "scene.json")
    assert (
        scene["state"] == "complete"
        and scene["defaultCollision"]
        and not scene["diagnostic"]
    )
    allrows = [e for d in source for e in d["template"]["entries"]]
    design = geo.RENDER.replace(
        'read("work/output/manta/manta.json")', "JSON.parse(fs.readFileSync(0))"
    )
    recipes = json.loads(
        subprocess.check_output(
            ["node", "--input-type=module", "-e", design],
            input=json.dumps(dict(entries=allrows)).encode(),
            cwd=geo.ROOT,
        )
    )
    audit = folder / "native/audit.json"
    final = geo.read(folder / "full-final.json")
    if audit.exists():
        photos = geo.read(audit)
        assert photos["meta"]["mode"] == "native"
        captures = [e["actual"] for e in photos["entries"]]
        assert {e["name"] for e in captures} == {e["name"] for e in final}
        final = captures
    origin = scene["stages"][0]["origin"]
    live = {a["name"]: a for a in final}
    assert len(live) == len(final) == len(allrows)
    used = set()
    tests = []
    grades = []
    for n, (part, s, step) in enumerate(
        zip(source, job["parts"], scene["stages"], strict=True), 1
    ):
        anchor = [v + d for v, d in zip(origin, s["offset"])]
        assert step["displacement"] < 0.08 and (n == 1 or step["snapped"])
        assert step["count"] == step["nativeCount"] == len(part["ids"])
        assert len(step["comparison"]["pairs"]) == len(part["ids"])
        matches = {i: live[name] for i, name, *_ in step["comparison"]["pairs"]}
        q = compare(
            s["template"]["entries"], anchor, list(matches.values()), part["ids"]
        )
        assert q["matched"] == len(part["ids"]) and not q["unexpected"]
        tests.append(
            dict(
                file=n,
                count=step["count"],
                origin=step["origin"],
                offset=s["offset"],
                snapped=step["snapped"],
                parent=step.get("parentLocation"),
                deviation=step["displacement"],
                rawRead=step["nativeCount"],
                presses=step["fireCount"],
                matching=step["nativeRoundtrip"],
                accepted=step.get("acceptClicks", 0),
                templates=step.get("templateClicks", 0),
                repositions=len(step["moves"]),
                station=step.get("clearStand"),
                maxErrorCm=q["maxPosition"],
                maxAngleDeg=q["maxDegrees"],
            )
        )
        for i, e, zone, expect in zip(
            part["ids"],
            part["template"]["entries"],
            part["zones"],
            s["template"]["entries"],
            strict=True,
        ):
            a = matches[i]
            assert a["name"] not in used
            used.add(a["name"])
            recipe = dict(recipes[i], zone=zone, wing=zone.startswith(("左翼", "右翼")))
            grades.append(
                dict(stage=n, **geo.entry(i, e, recipe, expect, a, anchor, 0))
            )
    assert len(used) == len(live)
    summary = dict(
        native=job.get("stockSkins", False),
        engine=scene["engine"],
        defaultCollision=scene["defaultCollision"],
        tests=tests,
        totals=geo.counts(grades),
        byStage=[
            geo.counts([r for r in grades if r["stage"] == i])
            for i in range(1, len(source) + 1)
        ],
    )
    if not audit.exists():
        for item in [summary["totals"], *summary["byStage"]]:
            for k in ("actorScaleOK", "visible"):
                item[k] = None
    geo.save(folder / "grades.json", summary)
    keys = "no stage zone actor tag positionOK angleOK model colorsOK themeOK vrtOK bse bseStored scaleOK geometryOK actorPositionError actorAngleError".split()
    with (folder / "grades.csv").open("w", encoding="utf-8-sig", newline="") as fp:
        w = csv.writer(fp)
        w.writerow(
            "编号 锤次 分区 实体 类型 位置 角度 模型 染色 皮肤 变体 目标缩放 缩放已保存 模型缩放 模型变换 位置误差cm 角度误差deg".split()
        )
        for g in grades:
            w.writerow([g.get(k) for k in keys])
    print(summary["totals"])
    print(
        [
            (
                r["file"],
                r["count"],
                r["deviation"],
                r["presses"],
                r["templates"],
                r["accepted"],
            )
            for r in tests
        ]
    )
    return summary


if __name__ == "__main__":
    for name in sys.argv[1:]:
        check(Path(name))
