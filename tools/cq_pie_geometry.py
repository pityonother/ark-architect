"""Check local UE component poses and material slots in the CQ TestMapArea photo audit.

From repository root: python -B -X utf8 tools/cq_pie_geometry.py
Writes only work/output/cq-pie/geometry.json. Each run reuses unchanged results
and rechecks new/replaced snapshots. Missing scenes remain pending.
Uses only offline data. Does not operate an editor or write assets.
"""

from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work"
DATA = WORK / "output/cq-pie"
SRC = ROOT / "local-data/collections/changqing-design"
SHAPES = WORK / "output/skins/index/all-shapes.json"
OUT = DATA / "geometry.json"
sys.path.insert(0, str(WORK / "devkit"))
import cq_atelier as at  # noqa: E402
from atelier_verify import axes  # noqa: E402

IDS = [i for i in range(1, 17) if i != 6]
# Local translation (cm), maximum angle of corresponding basis axes (degrees),
# and maximum absolute difference of relative scale along any axis.
LIMITS = (0.05, 0.05, 0.0005)


def read(p):
    return json.loads(p.read_bytes())


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def frame(tag, cls):
    """Host-specific local mounts, never extra hammer entries.

    Door and gate mounting offsets are calibrated on the dedicated lab's
    metal doors / shutters, hinged metal gates and the vertically moving
    Tek gate. Report these separately from raw recipe matches.
    """
    one = ((0.0, 0.0, 0.0), (1.0, 1.0, 1.0))
    if tag == "Wall_Large":
        return "wall-four", [((0, 0, z), one[1]) for z in (-450, -150, 150, 450)]
    if cls in {"Door_Metal_C", "Door_Short_Metal_C", "Window_Metal_BP_C"}:
        return "hinge-55", [((0, -55, 0), one[1])]
    if cls in {"BP_DoubleDoor_Metal_C", "Gate_Metal_C"}:
        d, z = (110, 0) if tag == "Door_Double" else (200, 300)
        return "mirror-hinge-" + str(d), [((0, -d, z), one[1]), ((0, d, z), (1, -1, 1))]
    if cls == "Gate_Tek_C":
        # The fixed vertical gate mount is not a hinged twin door.
        return "tek-lift", [((0, 0, 300), (3, 1, 1))]
    if cls == "BP_GarageDoor_Small_Tek_C":
        return "garage-pitch-90", [one]
    if tag.startswith("DecorBox_"):
        return "decor-axis", [one]
    return "direct", [one]


def mul(v, s):
    return tuple(x * k for x, k in zip(v, s))


def add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def attach(v, mount):
    x, y, z = v
    if mount == "decor-axis":
        return (z, y, -x)
    if mount == "garage-pitch-90":
        return (-z, y, x)
    return v


def plan_parts(opt, cls, flip=False):
    tag = opt["tag"]
    name, mounts = frame(tag, cls)
    # Unlike a reflection of the whole assembly, this host applies flip to
    # each local mesh scale. The tile end keeps its own x=-158 cm pivot.
    if flip and cls == "TekRoof_SM_C":
        name = "roof-flipped-x"
    result = defaultdict(list)
    for p in opt["parts"]:
        pitch, yaw, roll = p["rot"]
        base = attach(p["loc"], name)
        unit = [attach(v, name) for v in axes((roll, pitch, yaw))]
        # Base_Wall_Large uses four sibling mounts. Compare the Elven
        # single-wall pivot as in skins/render.js wallParts, not both
        # authored offsets (RootLoc and MeshLoc each contain -150).
        if (
            tag == "Wall_Large"
            and opt["mod"] == 1376200
            and opt["cid"] in (3, 5)
            and opt["n"] == 0
            and p["mesh"].endswith("/Wall_Stone_2.Wall_Stone_2")
        ):
            name = "wall-four-elven"
            base = (0, 0, -150)
        for offset, scale in mounts:
            # Engine exports the child mesh's local scale on its own axes.
            # Negative Y on the second hinge leaf reflects its basis.
            pos = add(offset, mul(base, scale))
            sign = (-1, 1, 1) if name == "roof-flipped-x" else (1, 1, 1)
            result[p["mesh"].casefold()].append(
                (p, pos, unit, mul(p["scale"], mul(scale, sign)))
            )
    return name, result


def delta(expected, c):
    _, pos, basis, scale = expected
    actual, rot, s = c["local"]
    axis = max(math.dist(x, y) for x, y in zip(basis, axes(rot)))
    return (
        math.dist(pos, actual),
        math.degrees(2 * math.asin(min(axis / 2, 1.0))),
        max(abs(x - y) for x, y in zip(s, scale)),
    )


def assignments(parts, seen, *, distance=delta):
    # A repeated mesh under multiple transforms must be used once per child.
    # Solve a small one-to-one assignment, not a set/path membership check.
    n = len(parts)
    if n != len(seen):
        return None
    errors = [[distance(p, c) for c in seen] for p in parts]

    @lru_cache(None)
    def best(i, used):
        if i == n:
            return 0, ()
        choices = []
        for j in range(n):
            if used & (1 << j):
                continue
            tail, order = best(i + 1, used | (1 << j))
            cost = sum(min(1e5, a / b) for a, b in zip(errors[i][j], LIMITS))
            choices.append((cost + tail, (j,) + order))
        return min(choices)

    return [(parts[i], seen[j], errors[i][j]) for i, j in enumerate(best(0, 0)[1])]


MID = re.compile(r"^MID_(.*)_\d+$", re.I)


def material(expected, actual):
    if not expected:
        return "bothEmpty" if not actual else "unresolvedSource"
    if not actual:
        return "missing"
    package = expected.split(".")[0]
    path = expected if "." in expected else package + "." + package.rsplit("/", 1)[-1]
    if actual.casefold() == path.casefold():
        return "path"
    short = path.rsplit(".", 1)[-1].casefold()
    name = actual.rsplit(".", 1)[-1].casefold()
    mid = MID.fullmatch(name)
    if mid and mid.group(1) == short:
        return "dynamicName"
    if mid and mid.group(1) == re.sub(r"_\d+$", "", short):
        return "dynamicStem"
    return "mismatch"


def slots(p, c, shapes, counts):
    mesh = shapes[p["mesh"].split(".")[0]]
    defaults = mesh["mats"]
    over = p["materials"]
    live = c["materials"]
    size = max(
        len(defaults), len(live), max((g[2] + 1 for g in mesh["groups"]), default=0)
    )
    # Some railings provide one extra override past the end of the mesh.
    # It is not a slot if neither UE nor an indexed mesh section uses it.
    counts["unusedOverrides"] += sum(bool(m) for m in over[size:])
    for i in range(size):
        override = over[i] if i < len(over) else None
        planned = override or (defaults[i] if i < len(defaults) else None)
        actual = live[i] if i < len(live) else None
        why = material(planned, actual)
        if i >= len(live):
            why = "missing"
        if i >= len(defaults) and not override:
            why = "unexpected"
        yield i, why, bool(override), planned, actual


def worst(a, b):
    return [max(x, y) for x, y in zip(a, b)]


def span(actor, shapes, origin):
    """World Z span of transformed mesh bounds relative to scene origin."""
    limits = []
    for c in actor["visible"]:
        shape = shapes.get(c["asset"].split(".")[0])
        if not shape:
            return None
        b = shape["bounds"]
        pos, rot, scale = c["world"]
        lo = hi = pos[2] - origin[2]
        for j, v in enumerate(axes(rot)):
            d = scale[j] * v[2]
            a, z = sorted((b[j] * d, b[j + 3] * d))
            lo += a
            hi += z
        limits.extend((lo, hi))
    if limits:
        return [round(min(limits), 4), round(max(limits), 4)]


def wall_seams(index, actors, tags, shapes, origin):
    a = actors[index]
    x, y, z = a["location"]
    want = [-600, -300, 0, 300]
    got = sorted(c["local"][0][2] for c in a["visible"])
    bounds = span(a, shapes, origin)
    seams = {}
    for side, sign in (("lower", -1), ("upper", 1)):
        candidates = []
        for i, other in actors.items():
            tag = tags.get(other["cl"], "")
            if not tag.startswith(("Wall", "Floor", "Ceiling")):
                continue
            u, v, w = other["location"]
            dist = math.hypot(u - x, v - y)
            wall = tag.startswith("Wall")
            target = (1200 if tag == "Wall_Large" else 750) if wall else 600
            if dist > (4 if wall else 260) or abs((w - z) * sign - target) > 1:
                continue
            candidates.append((not wall, dist, i, tag))
        if not candidates:
            continue
        _, dist, i, tag = min(candidates)
        adjacent = span(actors[i], shapes, origin)
        gap = None
        if bounds and adjacent:
            gap = bounds[0] - adjacent[1] if sign < 0 else adjacent[0] - bounds[1]
            gap = round(gap, 4)
        seams[side] = dict(
            index=i, tag=tag, distanceXY=round(dist, 3), spanZ=adjacent, gapZ=gap
        )
    return dict(
        index=index,
        targetZ=want,
        observedZ=got,
        spanZ=bounds,
        targetMatch=len(got) == 4
        and all(abs(x - y) <= LIMITS[0] for x, y in zip(want, got)),
        seams=seams,
    )


def flip_probe(p, planned, basis, comp):
    # The current workshop geometry() reverses X *after* local assembly.
    # Compare the two 3x4 affine transforms, not rendered silhouette or UVs.
    pos, rot, size = comp["local"]
    actual = axes(rot)
    err = max(
        math.dist(mul(unit, (-s, s, s)), mul(v, (k, k, k)))
        for unit, s, v, k in zip(basis, p["scale"], actual, size)
    )
    return dict(
        asset=p["mesh"],
        workshopX=-planned[0],
        observedX=pos[0],
        offsetError=math.dist(mul(planned, (-1, 1, 1)), pos),
        linearError=err,
        observedScale=size,
    )


def audit(path, project, state, shapes):
    run = read(path)
    meta = run["meta"]
    entries = read(project)["entries"]
    if meta["n"] != len(entries) or len(entries) != len(run["entries"]):
        raise ValueError("incomplete snapshot: " + path.name)
    counts, materials, attachments = Counter(), Counter(), Counter()
    cases, weak, bse = [], Counter(), []
    elven, flips = [], []
    actors = {a["index"]: a["actual"] for a in run["entries"]}
    tags = state["theme"]["tags"]
    maxall, maxgood = [0.0] * 3, [0.0] * 3
    seen = set()
    for row in run["entries"]:
        i = row["index"]
        if i in seen or i < 0 or i >= len(entries):
            raise ValueError("duplicate or invalid snapshot index")
        seen.add(i)
        e = entries[i]
        a = row["actual"]
        counts["entries"] += 1
        if not e["skinId"]:
            counts["baseOnly"] += 1
            continue
        counts["skinned"] += 1
        opt = state["lookup"][at._key(e, state["theme"]["tags"])]
        bse_fields = [s for s in opt["flags"] if s.startswith("BSE^")]
        tag = opt["tag"]
        cls = e["structure"].rsplit(".", 1)[-1]
        name, plan = plan_parts(opt, cls, e["bIsFlipped"])
        if name == "wall-four-elven":
            wall = wall_seams(i, actors, tags, shapes, meta["origin"])
            elven.append(wall)
            counts["elvenWalls"] += 1
            counts["elvenTargetMatch"] += int(wall["targetMatch"])
            for side in ("lower", "upper"):
                adj = wall["seams"].get(side)
                if adj and adj["gapZ"] is not None:
                    counts["wallSeams"] += 1
                    counts["wallGapsOver5cm"] += int(adj["gapZ"] > 5)
        attachments[name] += 1
        live = defaultdict(list)
        for comp in a["visible"]:
            live[comp["asset"].casefold()].append(comp)
        counts["visible"] += len(a["visible"])
        counts["expected"] += sum(len(parts) for parts in plan.values())
        mirror = []
        if e["bIsFlipped"]:
            counts["hostFlipFlag"] += 1
        issues = []
        top = [0.0] * 3
        material_error = False
        vrt = at.number(e, state)
        if (
            e["structure"].casefold() != a["cl"].casefold()
            or e["bIsFlipped"] != a["flip"]
            or a["skinStrings"] != [f"VRT^{vrt}"]
            or a["skin"] != at.SKIN
            or (a["cosmeticId"], a["cosmeticVariant"]) != (at.SLOT, at.CID)
        ):
            issues.append(dict(kind="identity"))
        for mesh in sorted(set(live) | set(plan)):
            pairs = assignments(plan[mesh], live[mesh])
            if pairs is None:
                issues.append(
                    dict(
                        kind="meshCount",
                        asset=mesh,
                        want=len(plan[mesh]),
                        got=len(live[mesh]),
                    )
                )
                continue
            for (p, pos, basis, scale), comp, err in pairs:
                if e["bIsFlipped"]:
                    mirror.append(flip_probe(p, pos, basis, comp))
                counts["pairedComponents"] += 1
                top = worst(top, err)
                if any(a > b for a, b in zip(err, LIMITS)):
                    issues.append(
                        dict(
                            kind="pose",
                            asset=p["mesh"],
                            want=[pos, basis, scale],
                            got=comp["local"],
                            errors=err,
                        )
                    )
                else:
                    counts["matchedComponents"] += 1
                    maxgood = worst(maxgood, err)
                for j, why, override, want, got in slots(p, comp, shapes, counts):
                    materials[why] += 1
                    if override:
                        counts["overrides"] += 1
                    if why in {"dynamicStem", "unresolvedSource"}:
                        weak[
                            why,
                            p["mesh"],
                            j,
                            want,
                            (got or "").rsplit(".", 1)[-1].rsplit("_", 1)[0],
                        ] += 1
                    if why in {"mismatch", "unexpected", "missing"}:
                        material_error = True
                        issues.append(
                            dict(kind=why, slot=j, asset=p["mesh"], want=want, got=got)
                        )
        pose_ok = not any(
            s["kind"] in {"meshCount", "pose", "identity"} for s in issues
        )
        counts["poseOK"] += int(pose_ok)
        counts["materialIssues"] += int(material_error)
        if mirror:
            diff = any(
                c["offsetError"] > LIMITS[0] or c["linearError"] > LIMITS[2]
                for c in mirror
            )
            counts["workshopFlipDiff"] += int(diff)
            counts["localRoofReflection"] += int(name == "roof-flipped-x")
            flips.append(
                dict(
                    index=i,
                    tag=tag,
                    cls=cls,
                    mode=name,
                    different=diff,
                    components=mirror,
                )
            )
        if bse_fields:
            counts["bse"] += 1
            counts["bseOK"] += int(pose_ok)
            bse.append(
                dict(
                    index=i,
                    fields=bse_fields,
                    vrt=vrt,
                    tag=tag,
                    passed=pose_ok,
                    maxErrors=top,
                )
            )
        if issues:
            cases.append(
                dict(index=i, tag=tag, cls=cls, skin=opt["cid"], vrt=vrt, issues=issues)
            )
        maxall = worst(maxall, top)
    return dict(
        id=meta["id"],
        name=meta["name"],
        counts=counts,
        materials=materials,
        attachments=attachments,
        maxErrors=maxall,
        maxMatchedErrors=maxgood,
        bse=bse,
        elvenWallAlignment=elven,
        workshopFlipComparison=flips,
        exceptions=cases,
        uncertainSlots=[
            dict(
                kind=k,
                asset=m,
                slot=j,
                expected=w,
                actualStem=a,
                count=n,
                usedByWorkshopSection=any(
                    group[2] == j for group in shapes[m.split(".")[0]]["groups"]
                ),
            )
            for (k, m, j, w, a), n in weak.most_common()
        ],
    )


def main():
    inputs = [
        Path(__file__),
        Path(at.__file__),
        WORK / "devkit/atelier_verify.py",
        SHAPES,
        WORK / "skins/render.js",
        DATA / "atelier/theme.json",
        DATA / "atelier/plan.json",
    ]
    version = sha256("".join(map(digest, inputs)).encode()).hexdigest()
    state = at.offline(DATA / "atelier")
    old = read(OUT) if OUT.exists() else {}
    prev = {o["id"]: o for o in old.get("scenes", []) if old.get("version") == version}
    result = []
    shapes = None
    pending = []
    for i in IDS:
        f = DATA / f"audit/{i:02}.json"
        if not f.exists():
            pending.append(i)
            continue
        h = state["theme"]["inputs"][i - 1]
        project = DATA / "boss.json" if i == 8 else SRC / (h + ".json")
        inputs = [digest(f), digest(project)]
        if i in prev and prev[i].get("sha256") == inputs:
            r = prev[i]
        else:
            if shapes is None:
                shapes = read(SHAPES)
            r = audit(f, project, state, shapes)
            if digest(f) != inputs[0]:
                raise ValueError("scene changed during analysis: " + str(f))
            r["sha256"] = inputs
        if r["id"] != i:
            raise ValueError("unexpected scene id")
        result.append(r)
    report = dict(
        version=version,
        pending=pending,
        limits=dict(
            localCentimeters=LIMITS[0], axisDegrees=LIMITS[1], absoluteScale=LIMITS[2]
        ),
        notes=[
            "Pose uses actual local transforms with host-specific mounts. Hinge, lift and garage mounts are calibrated on the TestMapArea scene.",
            "For the four-tier Elven wall the target uses the -150 cm local single-wall pivot from workshop drawParts before adding each tier offset.",
            "Unused overrides lie beyond the static mesh slot count, section references, and UE material list. They do not count as live slots.",
            "Wall seam gaps use transformed model bounds along Z in cm. Prefer wall neighbors within 4 cm XY, else closest floor/ceiling within 260 cm. Negative means overlapping height ranges, not a collision test.",
            "workshopFlipComparison isolates whole-assembly X reflection (skins/render.js geometry) versus observed PIE child transforms. Matrix differences need not change the appearance of symmetric parts.",
            "TekRoof_SM_C with flip=true negates local X scale while preserving pivots. Other observed flipped walls, gateframes and railings retain local mesh scales.",
            "Dynamic instances provide names only. dynamicStem ignores UE's numeric suffix, never interpreted as a verified parent chain.",
            "unresolvedSource indicates a blank offline material path and a populated PIE slot. usedByWorkshopSection only checks the indexed preview mesh.",
            "Base-only actors are outside the cosmetic transform test. This test does not validate particle output or screen color.",
        ],
        scenes=result,
    )
    for k in ["counts", "materials", "attachments"]:
        counts = Counter()
        for r in result:
            counts.update(r[k])
        report[k] = counts
    for k in ["maxErrors", "maxMatchedErrors"]:
        report[k] = [max((r[k][j] for r in result), default=0.0) for j in range(3)]
    temp = OUT.with_suffix(".tmp")
    temp.write_text(
        json.dumps(report, ensure_ascii=False, allow_nan=False, indent=1),
        encoding="utf8",
    )
    temp.replace(OUT)
    print(
        json.dumps(
            {k: v for k, v in report.items() if k not in {"version", "scenes", "notes"}}
        )
    )
    for r in result:
        if r["exceptions"]:
            print(
                r["id"],
                len(r["exceptions"]),
                Counter(a["tag"] for a in r["exceptions"]),
            )


if __name__ == "__main__":
    main()
