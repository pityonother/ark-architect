"""Compare White Ray cosmetic geometry against a TestMapArea actor audit.

Run from repository root:
  python -B -X utf8 tools/manta_bse.py --prepare
  python -B -X utf8 tools/manta_bse.py work/output/manta-pie/audit.json

Audit schema: {"meta":{"origin":[x,y,z],"yaw":0},"entries":[
{"index":0,"actual":scene.Test.actor_record(actor, True)}, ...]}.
Indices refer to the ORIGINAL design, not order within the hammer. Missing
entries are reported as unobserved, never counted as a scaling failure.
"""

import argparse
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import subprocess

from cq_pie_geometry import ROOT, LIMITS, axes, assignments, digest, read
from verdict import rotation_error, rpy, xyz

DESIGN = ROOT / "work/output/manta"
OUT = ROOT / "work/output/manta-pie"
SRC = DESIGN / "manta.json"
ZONES = DESIGN / "zones.json"

# Use the actual workshop render path, independently of the Atelier conversion.
# Keep the unscaled basis alongside the displayed transform. Some meshes are
# already non-uniformly scaled by the maker before any BSE is applied.
RENDER = """
import {Library} from './work/skins/library.js'
import {transformParts,drawParts} from './work/skins/render.js'
import fs from "node:fs";
const read=f=>JSON.parse(fs.readFileSync(f))
const cat=read("work/output/skins/index/all-catalog.json")
const db={...read('work/snap/catalog.json').classes,...read('work/output/skins/snap/catalog.json').classes}
const lib=new Library(cat,db),t=read("work/output/manta/manta.json")
const byKey=new Map(Object.entries(read('work/output/skins/index/all-shapes.json')).map(([p,v])=>[v.key,p+"."+p.split('/').at(-1)]))
const rows=t.entries.map((e,i)=>{
 const {look,bse}=lib.preview(e), parts=drawParts(cat,look)
 const rendered=bse?transformParts(parts,look,bse):parts
 if(look.partial||e.bIsFlipped) throw Error('Not supported: '+i)
 return {tag:look.tag, decor:look.decor, bse:bse?.scale??null, parts:rendered.map(([key,matrix],j)=>{
   const asset=byKey.get(key)
   if(!asset) throw Error('Missing shape '+key)
   return {asset,matrix,base:parts[j][1],bounds:cat.models[key].bounds}
 })}
})
process.stdout.write(JSON.stringify(rows))
"""


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(obj, ensure_ascii=False, allow_nan=False), encoding="utf-8"
    )


def values(params, key):
    return [p.split("^", 1)[1] for p in params if p.startswith(key + "^")]


def design():
    raw = read(SRC)["entries"]
    rows = json.loads(
        subprocess.check_output(["node", "--input-type=module", "-e", RENDER], cwd=ROOT)
    )
    for e, recipe, zone in zip(raw, rows, read(ZONES)["zones"], strict=True):
        recipe["zone"] = zone
        recipe["wing"] = zone.startswith(("左翼 ·", "右翼 ·"))
        fields = values(e["skinData"]["stringParams"], "BSE")
        if len(fields) > 1 or bool(fields) != bool(recipe["bse"]):
            raise ValueError(("invalid BSE", fields, recipe))
        if fields:
            x, y, z, scale = map(float, fields[0].split("|"))
            if any([x, y, z]) or abs(scale - recipe["bse"]) > 1e-7:
                raise ValueError(("not a direct scale", fields, recipe["bse"]))
    return raw, rows


def plan(part):
    m = part["matrix"]
    cols = [m[i::4] for i in range(3)]
    size = [math.hypot(*v) for v in cols]
    dirs = [[k / s for k in v] for v, s in zip(cols, size)]
    return part, m[3::4], dirs, size


def _axis_error(directions, transform):
    # The workshop's normalized matrix columns include the reflection sign.
    # A UE transform stores it separately and can move a pair of signs into
    # a 180-degree rotation without changing the matrix.
    _, rotation, scales = transform
    worst = max(
        math.dist(want, [v * math.copysign(1, s) for v in axis])
        for want, axis, s in zip(directions, axes(rotation), scales, strict=True)
    )
    return math.degrees(2 * math.asin(min(1.0, worst / 2)))


def _local_delta(expected, component):
    _, pos, directions, size = expected
    local = component["local"]
    return (
        math.dist(pos, local[0]),
        _axis_error(directions, local),
        max(abs(abs(x) - y) for x, y in zip(local[2], size, strict=True)),
    )


def measure(recipe, actor):
    planned, live = defaultdict(list), defaultdict(list)
    for part in recipe["parts"]:
        planned[part["asset"].casefold()].append(plan(part))
    for c in actor["visible"]:
        live[c["asset"].casefold()].append(c)
    if {k: len(v) for k, v in planned.items()} != {k: len(v) for k, v in live.items()}:
        return dict(model=False, actualMeshes=[c["asset"] for c in actor["visible"]])
    errors = [0.0, 0.0, 0.0]
    world_error = 0.0
    world_angle = 0.0
    host_rows = list(zip(*axes(actor["rotation"])))
    ratios = []
    components = []
    for key, group in planned.items():
        for (part, pos, dirs, target), c, diff in assignments(
            group, live[key], distance=_local_delta
        ):
            errors = [max(p, q) for p, q in zip(errors, diff)]
            base = [math.hypot(*part["base"][i::4]) for i in range(3)]
            observed = c["world"][2]
            world_dirs = [
                [sum(x * y for x, y in zip(row, v)) for row in host_rows] for v in dirs
            ]
            world_angle = max(world_angle, _axis_error(world_dirs, c["world"]))
            world_error = max(
                world_error, *[abs(abs(v) - t) for v, t in zip(observed, target)]
            )
            factors = [abs(v) / t for v, t in zip(observed, base)]
            ratios.extend(factors)
            components.append(
                dict(
                    asset=part["asset"],
                    wanted=[pos, dirs, target],
                    actualLocal=c["local"],
                    actualWorldScale=observed,
                    worldToBase=factors,
                )
            )
    factor = recipe["bse"] or 1.0
    err = max(abs(s - factor) for s in ratios)
    scale = err <= LIMITS[2] and errors[2] <= LIMITS[2] and world_error <= LIMITS[2]
    if scale:
        status = "match"
    elif recipe["bse"] and max(abs(s - 1) for s in ratios) <= LIMITS[2]:
        status = "unit"
    else:
        status = "other"
    return dict(
        model=True,
        components=components,
        localErrors=errors,
        worldAngleError=world_angle,
        worldScaleError=world_error,
        observedMin=min(ratios),
        observedMax=max(ratios),
        factorError=err,
        scaleStatus=status,
        scaleOK=scale,
        geometryOK=scale
        and world_angle <= LIMITS[1]
        and all(x <= lim for x, lim in zip(errors, LIMITS)),
    )


def entry(i, e, recipe, expected, live, origin, yaw):
    flags = e["skinData"]["stringParams"]
    row = dict(
        index=i,
        no=i + 1,
        zone=recipe["zone"],
        wing=recipe["wing"],
        tag=recipe["tag"],
        decor=recipe["decor"],
        bse=recipe["bse"],
        targetVrt=values(expected["skinData"]["stringParams"], "VRT"),
        meshes=[p["asset"] for p in recipe["parts"]],
        built=live is not None,
    )
    if live is None:
        return row
    vec = xyz(e)
    pos = [
        p + sum(k * v for k, v in zip(axis, vec))
        for p, axis in zip(origin, zip(*axes((0, 0, yaw))))
    ]
    roll, pitch, heading = rpy(e)
    dp = math.dist(pos, live["location"])
    dr = rotation_error((roll, pitch, heading + yaw), live["rotation"])
    strings = live["skinStrings"]
    row.update(
        actor=live["name"],
        actorScale=live.get("actorScale"),
        actorScaleOK=all(abs(v - 1.0) <= LIMITS[2] for v in live["actorScale"])
        if "actorScale" in live
        else None,
        actorPositionError=dp,
        actorAngleError=dr,
        positionOK=dp <= LIMITS[0],
        angleOK=dr <= LIMITS[1],
        classOK=live["cl"] == e["structure"],
        flipOK=live["flip"] == e["bIsFlipped"],
        visible=not live.get("hidden", False),
        colorsOK=(live["colors"] + [0] * 6)[:6] == (e["colors"] + [0] * 6)[:6],
        themeOK=(live["skin"], live["cosmeticId"], live["cosmeticVariant"])
        == (expected["skin"], expected["skinId"], expected["skinVariant"]),
        actualTheme=[live["skin"], live["cosmeticId"], live["cosmeticVariant"]],
        actualStrings=strings,
        vrtOK=values(strings, "VRT") == row["targetVrt"],
        bseStored=values(strings, "BSE") == values(flags, "BSE")
        if recipe["bse"]
        else None,
        **measure(recipe, live),
    )
    row["fullPoseOK"] = row["actorScaleOK"] is not False and all(
        row.get(k)
        for k in ("visible", "classOK", "flipOK", "positionOK", "angleOK", "geometryOK")
    )
    return row


def counts(rows):
    totals = dict(total=len(rows))
    for k in (
        "built",
        "classOK",
        "actorScaleOK",
        "positionOK",
        "angleOK",
        "colorsOK",
        "visible",
        "themeOK",
        "vrtOK",
        "model",
        "scaleOK",
        "geometryOK",
        "fullPoseOK",
    ):
        totals[k] = sum(bool(r.get(k)) for r in rows)
    has = [r for r in rows if r["bse"]]
    totals["bse"] = len(has)
    totals["bseStored"] = sum(bool(r.get("bseStored")) for r in has)
    for k in ("built", "model", "scaleOK", "geometryOK", "fullPoseOK"):
        totals["bse" + k[0].upper() + k[1:]] = sum(bool(r.get(k)) for r in has)
    totals["bseUnit"] = sum(r.get("scaleStatus") == "unit" for r in has)
    totals["bseOther"] = sum(r.get("scaleStatus") == "other" for r in has)
    return totals


def csv_out(path, rows, mode):
    def status(r):
        if not r["built"]:
            return "未观察到实体"
        if not r["model"]:
            return "可见模型不符，无法核验缩放"
        if not r["scaleOK"]:
            return "仍为默认尺寸" if r["scaleStatus"] == "unit" else "缩放不符"
        if not r["geometryOK"]:
            return "尺寸相同，局部变换不符"
        if not r["fullPoseOK"]:
            return "组件吻合，请复查宿主姿态"
        return "几何吻合"

    fields = {
        "no": "序号",
        "index": "原稿零基索引",
        "zone": "区域",
        "tag": "类型",
        "built": "有实体",
        "visible": "实体未隐藏",
        "themeOK": "主题一致",
        "vrtOK": "变体编号一致",
        "colorsOK": "染色一致",
        "model": "可见模型一致",
        "bse": "工坊BSE倍率",
        "bseStored": "BSE原文保留",
        "observedMin": "实测最小倍率",
        "observedMax": "实测最大倍率",
        "actorScaleOK": "宿主保持1倍",
        "actorPositionError": "宿主位置误差cm",
        "actorAngleError": "宿主转角误差度",
    }
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "实测批次类型",
                *fields.values(),
                "局部位置误差cm",
                "局部转角误差度",
                "局部缩放误差",
                "几何核验",
                "现场皮肤参数",
            ]
        )
        for row in rows:
            w.writerow(
                [
                    mode,
                    *(row.get(k) for k in fields),
                    *row.get("localErrors", [""] * 3),
                    status(row),
                    " / ".join(row.get("actualStrings", [])),
                ]
            )


def audit(path, raw, recipes, template, job=None):
    snap = read(path)
    origin = snap["meta"]["origin"]
    yaw = snap["meta"].get("yaw", 0)
    actors = {}
    names = set()
    for r in snap["entries"]:
        i = r["index"]
        a = r.get("actual")
        if a is None:
            continue
        if not 0 <= i < len(raw) or i in actors or a["name"] in names:
            raise ValueError(("bad or duplicated actor", i, a["name"]))
        actors[i] = a
        names.add(a["name"])
    expected = read(template)["entries"]
    if job:
        # The orientation coupons and height study deliberately move some pieces.
        # Match their requested poses but use the original skin mesh and BSE.
        (part,) = read(job)["parts"]
        pairs = list(zip(part["ids"], part["template"]["entries"], strict=True))
        for i, e in pairs:
            if any(
                e[k] != expected[i][k] for k in expected[i] if k not in ("loc", "rot")
            ):
                raise ValueError(("unexpected change in study input", i))
    else:
        pairs = list(enumerate(raw))
    if set(actors) - {i for i, e in pairs}:
        raise ValueError("Unmapped actor in sample")
    rows = [
        entry(i, e, recipes[i], expected[i], actors.get(i), origin, yaw)
        for i, e in pairs
    ]
    grouped = {
        "all": rows,
        "decor": [r for r in rows if r["decor"]],
        "structure": [r for r in rows if not r["decor"]],
        "wings": [r for r in rows if r["wing"]],
    }
    sections = defaultdict(list)
    for r in rows:
        sections[r["zone"]].append(r)
    totals = {k: counts(v) for k, v in grouped.items()}
    report = dict(
        meta=snap["meta"],
        sourceSha256=digest(SRC),
        snapshotSha256=digest(path),
        themeSha256=digest(template),
        jobSha256=digest(job) if job else None,
        tolerance=dict(cm=LIMITS[0], degrees=LIMITS[1], scale=LIMITS[2]),
        groups=totals,
        zones={k: counts(v) for k, v in sections.items()},
        entries=rows,
    )
    outfile = path.with_suffix(".geometry.json")
    save(outfile, report)
    mode = snap["meta"].get("mode", "unknown")
    label = {"native": "原版模板锤现场", "visualControl": "单独外观对照"}.get(
        mode, mode
    )
    csv_out(path.with_suffix(".geometry.csv"), rows, label)
    print(outfile)
    for name, v in totals.items():
        print(name, v)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit", nargs="*", type=Path)
    parser.add_argument("--theme", type=Path, default=OUT / "unified.json")
    parser.add_argument("--job", type=Path)
    parser.add_argument("--prepare", action="store_true")
    args = parser.parse_args()
    raw, recipes = design()
    if args.prepare:
        save(OUT / "workshop-geometry.json", dict(sha256=digest(SRC), entries=recipes))
        print(
            "Workshop",
            len(recipes),
            "actors",
            sum(len(r["parts"]) for r in recipes),
            "components",
            sum(bool(r["bse"]) for r in recipes),
            "BSE",
        )
    for path in args.audit or ([] if args.prepare else [OUT / "audit.json"]):
        audit(path, raw, recipes, args.theme, args.job)


if __name__ == "__main__":
    main()
