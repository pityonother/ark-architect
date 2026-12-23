"""Read native collision evidence from uncooked DevKit packages, with no editor session."""

from pathlib import Path
from functools import lru_cache
from collections import Counter
import json, struct, sys, itertools, math, argparse
import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "snap"), str(HERE.parent / "mesh")]
from catalog import Asset, DEFAULT_ROOT, path_to_asset, i32, metadata
from mesh_cache import exports, rot_matrix

root = DEFAULT_ROOT
ZERO = (0, 0, 0)
ONE = (1, 1, 1)


def asset(k):
    return Asset(path_to_asset(root, k.split(".")[0]).read_bytes())


@lru_cache(None)
def components(k):
    if not k.startswith("/Game/"):
        return {}
    a = asset(k)
    result = {
        key: v.copy() for key, v in components(metadata(a.data, "ParentClass")).items()
    }
    for _, name, kind, _, lo, hi in exports(a):
        if kind != "StaticMeshComponent":
            continue
        info = result.setdefault(name, {})
        for key, t in [
            ("StaticMesh", "Object"),
            ("RelativeLocation", "Struct"),
            ("RelativeRotation", "Struct"),
            ("RelativeScale3D", "Struct"),
            ("bGenerateOverlapEvents", "Bool"),
            ("bHiddenInGame", "Bool"),
        ]:
            pos = a.field(key, t + "Property", lo, hi)
            if pos < 0:
                continue
            val = a.parse(key, t, lo, hi)
            if t == "Object":
                val = (val or "").split(".")[0]
                info["definedBy"] = k
            info[key] = val
    return result


def fields(a, lo, hi, f, t):
    p = lo
    while (p := a.field(f, t, p, hi)) > 0:
        yield p
        p += 16


def array(d, i, structures=True):
    new = i32(d, i + 16) == 1
    header = (61 if structures else 37) if new else 33
    start = i + header
    ct = i32(d, start)
    end = start + i32(d, i + (header - 5 if new else 16))
    if not 0 <= ct < 100000 or end > len(d):
        raise ValueError("bad array bounds")
    return ct, start + 4 + (49 if structures and not new else 0), end


def rotation(q):
    x, y, z, w = q
    if abs(np.linalg.norm(q) - 1) > 0.002:
        raise ValueError("invalid quaternion")
    return np.array(
        [
            [1 - 2 * y * y - 2 * z * z, 2 * x * y - 2 * z * w, 2 * x * z + 2 * y * w],
            [2 * x * y + 2 * z * w, 1 - 2 * x * x - 2 * z * z, 2 * y * z - 2 * x * w],
            [2 * x * z - 2 * y * w, 2 * y * z + 2 * x * w, 1 - 2 * x * x - 2 * y * y],
        ]
    )


def box(mid, extent, rot=ZERO):
    pts = np.array(list(itertools.product([-1, 1], repeat=3)), float) * np.array(extent)
    faces = []
    for j in range(3):
        for side in [0, 1]:
            a, b, c, d = [k for k in range(8) if k >> j & 1 == side]
            faces.extend([[a, b, c], [b, c, d]])
    return pts @ rot_matrix(rot).T + mid, np.asarray(faces)


def convex(a, lo, hi):
    d = a.data
    nv, p, end = array(d, lo)
    assert p + nv * 24 == end and 4 <= nv <= 2048, (nv, p, end)
    v = np.frombuffer(d, offset=p, dtype="<f8", count=nv * 3).reshape(-1, 3)
    idx = a.field("IndexData", "ArrayProperty", lo, hi)
    assert idx > 0
    ni, p, end = array(d, idx, False)
    assert p + ni * 4 == end and ni % 3 == 0 and ni >= 12, (ni, p, end)
    f = np.frombuffer(d, offset=p, dtype="<i4", count=ni).reshape(-1, 3)
    assert f.min() >= 0 and f.max() < nv
    tx = a.field("Transform", "StructProperty", lo, hi)
    if tx > 0:
        q = a.field("Rotation", "StructProperty", tx, hi)
        scale = a.parse("Scale3D", "Struct", tx, hi, ONE)
        trans = a.parse("Translation", "Struct", tx, hi, ZERO)
        R = rotation(struct.unpack_from("<4d", d, q + 49)) if q > 0 else np.eye(3)
        v = (v * scale) @ R.T + trans
    return v, f


@lru_cache(None)
def bodies(m):
    a = asset(m)
    res = []
    for _, _, kind, _, lo, hi in exports(a):
        if kind != "BodySetup":
            continue
        if a.field("AggGeom", "StructProperty", lo, hi) < 0:
            continue
        for key in ("ConvexElems", "BoxElems", "SphereElems", "SphylElems"):
            pos = a.field(key, "ArrayProperty", lo, hi)
            if pos < 0:
                continue
            count, start, end = array(a.data, pos)
            if not count:
                continue
            convexes = key == "ConvexElems"
            heads = list(
                fields(
                    a,
                    start,
                    end,
                    "VertexData" if convexes else "Center",
                    "ArrayProperty" if convexes else "StructProperty",
                )
            )
            assert len(heads) == count, (m, key, len(heads), count)
            for begin, stop in zip(heads, heads[1:] + [end]):
                if convexes:
                    v, f = convex(a, begin, stop)
                else:
                    center = a.parse("Center", "Struct", begin, stop, ZERO)
                    rot = a.parse("Rotation", "Struct", begin, stop, ZERO)
                    if key == "BoxElems":
                        extent = [a.parse(q, "Float", begin, stop) / 2 for q in "XYZ"]
                    else:
                        radius = a.parse("Radius", "Float", begin, stop)
                        length = a.parse("Length", "Float", begin, stop, 0)
                        extent = [radius, radius, radius + length * 0.5]
                    v, f = box(center, extent, rot)
                res.append((v, f, key))
    return res


def vector(v):
    mag = np.linalg.norm(v)
    if mag < 1e-8:
        return None
    n = v / mag
    return n if n[np.argmax(abs(n))] > 0 else -n


def compact(points, faces):
    if (
        not np.isfinite(points).all()
        or np.ptp(points, axis=0).min() < 0.001
        or np.max(abs(points)) > 100000
    ):
        raise ValueError("invalid convex bounds")
    norms = {}
    e = {}
    for tri in faces:
        a, b, c = points[tri]
        n = vector(np.cross(b - a, c - a))
        if n is None:
            continue
        # UE may triangulate quads. Discard coplanar diagonals in the wire overlay.
        key = tuple(np.round(n, 6))
        norms[key] = n
        for i, j in zip(tri, np.roll(tri, -1)):
            pair = tuple(sorted((int(i), int(j))))
            e.setdefault(pair, set()).add(key)
    edges = []
    directions = {}
    for (i, j), planes in e.items():
        if len(planes) < 2:
            continue
        d = vector(points[j] - points[i])
        if d is None:
            continue
        edges.extend([i, j])
        directions[tuple(np.round(d, 6))] = d
    if len(norms) < 3 or len(directions) < 3:
        raise ValueError("degenerate convex")

    def flat(v, dec=6):
        return [
            float(x) if x != int(x) else int(x)
            for x in np.round(np.asarray(v).flatten(), dec)
        ]

    return dict(
        v=flat(points, 4),
        e=edges,
        n=flat(list(norms.values())),
        d=flat(list(directions.values())),
    )


def build(output=HERE):
    cat = json.loads((HERE.parent / "snap/catalog.json").read_bytes())["classes"]
    refs = {}
    models = []
    dedup = {}
    origins = {}
    errors = {}
    datasets = Counter()
    for bp, meta in cat.items():
        c = components(bp)
        chosen = {
            n: d
            for n, d in c.items()
            if (
                "collision" in n.lower()
                or d.get("StaticMesh", "").split("/")[-1].startswith("CM_")
            )
            and d.get("StaticMesh", "").startswith("/Game/")
        }
        rec = None
        for kind, cs in [
            ("component", chosen),
            ("mesh", {"StructureMesh": c.get("StructureMesh", {})}),
        ]:
            parts = []
            sources = []
            approximate = False
            for name, info in cs.items():
                m = info.get("StaticMesh", "")
                if not m.startswith("/Game/") or m.endswith(("/Cube", "/SM_Sphere")):
                    continue
                if name == "StructureMesh" and bp.split(".")[-1].startswith(
                    "StructureTurret"
                ):
                    continue
                p = info.get("RelativeLocation", ZERO)
                rot = info.get("RelativeRotation", ZERO)
                scale = info.get("RelativeScale3D", ONE)
                if any(abs(x) < 1e-7 for x in scale):
                    continue
                try:
                    raw = bodies(m)
                    if not raw:
                        continue
                    bits = [
                        compact((v * scale) @ rot_matrix(rot).T + p, f)
                        for v, f, key in raw
                    ]
                    parts += bits
                    datasets.update(key for v, f, key in raw)
                    approximate |= any(
                        key in ("SphereElems", "SphylElems") for v, f, key in raw
                    )
                    sources.append(
                        dict(
                            component=name,
                            mesh=m,
                            owner=info.get("definedBy"),
                            position=p,
                            rotation=rot,
                            scale=scale,
                            types=[key for _, _, key in raw],
                        )
                    )
                except Exception as ex:
                    errors[m] = repr(ex)
            if parts:
                rec = dict(kind=kind, parts=parts)
                if approximate:
                    rec["envelope"] = True
                origins[bp] = sources
                break
        if not rec:
            rules = meta.get("rules", {})
            ext = rules.get("PlacementEncroachmentBoxExtent")
            if ext and min(ext) > 0 and max(ext) < 10000:
                rec = dict(
                    kind="probe",
                    parts=[
                        compact(
                            *box(
                                rules.get("PlacementEncroachmentCheckOffset", ZERO),
                                ext,
                                rules.get("PlacementTraceRotOffset", ZERO),
                            )
                        )
                    ],
                )
        if rec:
            key = json.dumps(rec, separators=(",", ":"))
            if key not in dedup:
                dedup[key] = len(models)
                models.append(rec)
            refs[bp] = dedup[key]
    stats = dict(
        classes=len(cat),
        known=len(refs),
        models=len(models),
        kinds=Counter(models[j]["kind"] for j in refs.values()),
        envelopes=sum("envelope" in models[j] for j in refs.values()),
        primitives=datasets,
        distinctMeshes=len({v["mesh"] for shapes in origins.values() for v in shapes}),
    )
    for name, obj in [
        ("shapes.json", dict(classes=refs, models=models, stats=stats)),
        (
            "origins.json",
            dict(origins=origins, errors=errors, missing=sorted(set(cat) - set(refs))),
        ),
    ]:
        (output / name).write_text(
            json.dumps(obj, separators=(",", ":"), ensure_ascii=False), encoding="utf8"
        )
    print(stats)
    print(
        "Errors", len(errors), [(k.split("/")[-1], v) for k, v in errors.items()][:10]
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--content", type=Path, default=DEFAULT_ROOT)
    root = parser.parse_args().content
    build()
