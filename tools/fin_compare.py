"""Compare actual UE component poses of the left fin against visual control.

python -B -X utf8 tools/fin_compare.py work/output/manta-pie/rayFin1/TRIAL

The baseline is a staged visual reference, never evidence of hammer placement.
Only the new trial's small decorative boxes provide candidate components. Both
files must report zero yaw. No workshop geometry or template is consulted.
"""

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "work/output/manta-pie/ray1/scaled/audit.json"
BOX = "StructureBP_DecorBox_Small_C"
LEFT = range(736, 1056)
OFFSET = (-1200, 0, 0)
LIMITS = (0.05, 0.05, 0.0005)  # cm, degrees, absolute scale


def vec(v):
    if len(v) != 3 or not all(map(math.isfinite, v)):
        raise ValueError(f"Expected a finite XYZ: {v}")
    return tuple(v)


def basis(rotation, scale):
    # UE Rotator.to_tuple() reports roll, pitch, yaw. Include the sign of each
    # axis in its direction, so equivalent mirrored Euler forms compare equal.
    r, p, y = map(math.radians, rotation)
    cr, cp, cy = map(math.cos, (r, p, y))
    sr, sp, sy = map(math.sin, (r, p, y))
    axes = (
        (cp * cy, cp * sy, sp),
        (sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp),
        (-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp),
    )
    if 0 in scale:
        raise ValueError("Cannot evaluate orientation of a zero-scale mesh")
    return tuple(tuple(v * math.copysign(1, s) for v in a) for a, s in zip(axes, scale))


def collect(audit, original, joined=False):
    meta = audit["meta"]
    mode = "visualControl" if original else "native"
    if meta["mode"] != mode or meta["yaw"] != 0:
        raise ValueError(f"Expected {mode} with yaw=0, got {meta}")
    ref = vec(meta["origin"])
    delta = (0, 0, 0) if original or joined else OFFSET
    seen, actors, invisible, items = set(), 0, [], []
    for row in sorted(audit["entries"], key=lambda r: r["index"]):
        i, a = row["index"], row["actual"]
        if i in seen:
            raise ValueError(f"Repeated audit index {i}")
        seen.add(i)
        include = (
            i in LEFT
            if original
            else (not joined or i >= 365) and a["cl"].rsplit(".", 1)[-1] == BOX
        )
        if not include:
            continue
        actors += 1
        if a["hidden"] or not a["visible"]:
            invisible.append(i)
            continue
        if len(a["colors"]) != 6:
            raise ValueError(f"Invalid dye slots on {a['name']}")
        for j, mesh in enumerate(a["visible"]):
            pos, rot, scale = map(vec, mesh["world"])
            items.append(
                dict(
                    index=i,
                    actor=a["name"],
                    component=j,
                    asset=mesh["asset"],
                    xyz=tuple(x - o + d for x, o, d in zip(pos, ref, delta)),
                    rot=rot,
                    scale=scale,
                    axes=basis(rot, scale),
                    colors=tuple(a["colors"]),
                )
            )
    if original and [m["index"] for m in items] != list(LEFT):
        raise ValueError("Expected one visible mesh for each original left wing actor")
    return items, actors, invisible


def delta(a, b):
    chord = max(math.dist(u, v) for u, v in zip(a["axes"], b["axes"]))
    return (
        math.dist(a["xyz"], b["xyz"]),
        math.degrees(2 * math.asin(min(1, chord / 2))),
        max(abs(abs(x) - abs(y)) for x, y in zip(a["scale"], b["scale"])),
    )


def pair(want, seen):
    # Find a maximum cardinality set of fully matching meshes first. Then
    # reserve any remaining geometry-only matches. The last pass pairs nearby
    # same-asset leftovers for diagnosis and cannot inflate the pass count.
    grouped = defaultdict(list)
    for j, b in enumerate(seen):
        grouped[b["asset"].casefold()].append(j)
    edges, fallback = defaultdict(list), []
    for i, a in enumerate(want):
        for j in grouped[a["asset"].casefold()]:
            d = math.dist(a["xyz"], seen[j]["xyz"])
            fallback.append((d, i, j))
            if d <= LIMITS[0] and all(
                v <= lim for v, lim in zip(delta(a, seen[j]), LIMITS)
            ):
                edges[i].append(j)
    pairs, used = {}, set()
    for require_dye in (True, False):
        owners = {}

        def visit(i, touched):
            for j in edges[i]:
                if j in used or j in touched:
                    continue
                if require_dye and want[i]["colors"] != seen[j]["colors"]:
                    continue
                touched.add(j)
                if j not in owners or visit(owners[j], touched):
                    owners[j] = i
                    return True
            return False

        for i in range(len(want)):
            if i not in pairs:
                visit(i, set())
        pairs.update((i, j) for j, i in owners.items())
        used.update(owners)
    for _, i, j in sorted(fallback):
        if i not in pairs and j not in used:
            pairs[i] = j
            used.add(j)
    return pairs, set(range(len(seen))) - used


def compare(reference, trial, joined=False):
    want, _, _ = collect(reference, True)
    found, boxes, invisible = collect(trial, False, joined)
    pairs, extras = pair(want, found)
    rows = []
    aligned = [(i, pairs.get(i)) for i in range(len(want))]
    aligned.extend((None, j) for j in sorted(extras))
    for i, j in aligned:
        a = want[i] if i is not None else None
        b = found[j] if j is not None else None
        both = a is not None and b is not None
        err = delta(a, b) if both else (None, None, None)
        pos, ori, sc = [both and x <= lim for x, lim in zip(err, LIMITS)]
        dye = both and a["colors"] == b["colors"]
        geom = pos and ori and sc
        if not both:
            result = "extra" if not a else "missing"
        else:
            result = "ok" if geom and dye else "mismatch"
        line = dict(
            status=result,
            asset=(a or b)["asset"],
            positionCm=err[0],
            angleDeg=err[1],
            scaleError=err[2],
            positionOK=pos,
            angleOK=ori,
            scaleOK=sc,
            colorsOK=dye,
            geometryOK=geom,
            fullOK=geom and dye,
        )
        for prefix, item in [("reference", a), ("trial", b)]:
            for k in ("index", "actor", "component", "xyz", "rot", "scale", "colors"):
                v = item[k] if item else None
                line[prefix + "_" + k] = json.dumps(v) if isinstance(v, tuple) else v
        rows.append(line)
    status = Counter(r["status"] for r in rows)
    report = dict(
        originShiftCm=(0, 0, 0) if joined else OFFSET,
        referenceRangeZeroBased=[LEFT.start, LEFT.stop - 1],
        limits=dict(positionCm=LIMITS[0], angleDeg=LIMITS[1], scaleError=LIMITS[2]),
        referenceMeshes=len(want),
        smallBoxes=boxes,
        invisibleBoxIndices=invisible,
        visibleMeshes=len(found),
        matchedAsset=len(pairs),
        missing=status["missing"],
        extra=status["extra"],
        mismatch=status["mismatch"],
        totals={
            k: sum(r[k] for r in rows)
            for k in (
                "positionOK",
                "angleOK",
                "scaleOK",
                "colorsOK",
                "geometryOK",
                "fullOK",
            )
        },
        maxErrors={
            k: max((r[k] for r in rows if r[k] is not None), default=None)
            for k in ("positionCm", "angleDeg", "scaleError")
        },
        assets={
            asset: dict(
                reference=sum(i["asset"] == asset for i in want),
                trial=sum(i["asset"] == asset for i in found),
                fullOK=sum(r["fullOK"] for r in rows if r["asset"] == asset),
            )
            for asset in sorted({r["asset"] for r in rows})
        },
        passed=status["ok"] == len(want) and not extras and not invisible,
    )
    return report, rows


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("trial", type=Path)
    cli.add_argument(
        "--joined",
        action="store_true",
        help="First 365 actors form the unchanged central hall.",
    )
    args = cli.parse_args()
    folder = args.trial
    baseline = REFERENCE.read_bytes()
    actual = (folder / "native/audit.json").read_bytes()
    summary, rows = compare(json.loads(baseline), json.loads(actual), args.joined)
    summary.update(
        referenceSha256=sha256(baseline).hexdigest(),
        trialSha256=sha256(actual).hexdigest(),
    )
    with (folder / "fin-compare.csv").open(
        "w", newline="", encoding="utf-8-sig"
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (folder / "fin-compare.json").write_text(
        json.dumps(summary, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({k: v for k, v in summary.items() if k != "assets"}))
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
