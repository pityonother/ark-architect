"""Check local preview buffer layout, sample coverage and maximum envelope deviations."""

import collections
import json
import sys
from pathlib import Path
import numpy as np

sys.dont_write_bytecode = True
from mesh_cache import (
    rot_matrix,
    preview_model,
    inspect_component,
    rig_model,
    mirrored_gateway,
)

base = Path(__file__).resolve().parent
source = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else base
kit = Path(sys.argv[1] if len(sys.argv) > 1 else "C:/ADK101")
meta = json.loads((source / "meshes.json").read_bytes())
catalog = json.loads((base.parent / "snap/catalog.json").read_bytes())["classes"]
buf = (source / "meshes.bin").read_bytes()
query = inspect_component(kit)
ranges = set()
for k, r in meta.items():
    o, nv, nf = r["offset"], r["vertices"], r["indices"]
    assert (
        o % 4 == 0
        and 0 < nv
        and nf % 3 == 0
        and 0 < nf
        and o + nv * 12 + nf * 4 <= len(buf)
    )
    pts = np.frombuffer(buf, dtype="<f4", offset=o, count=nv * 3).reshape(-1, 3)
    idx = np.frombuffer(buf, dtype="<u4", offset=o + nv * 12, count=nf)
    assert idx.max() < nv and np.isfinite(pts).all()
    assert np.allclose(np.r_[pts.min(0), pts.max(0)], r["bounds"], atol=0.001)
    assert r["uvOffset"] == o + nv * 12 + nf * 4
    assert r["normalOffset"] == r["uvOffset"] + 4 * nv
    assert len(r["materialPaths"]) == len(r["materials"])
    assert all(
        m.startswith("/Game/") or m.startswith("/Engine/") for m in r["materialPaths"]
    ), k
    uv = np.frombuffer(buf, dtype="<f2", offset=r["uvOffset"], count=nv * 2).reshape(
        -1, 2
    )
    no = np.frombuffer(
        buf, dtype=np.int8, offset=r["normalOffset"], count=nv * 4
    ).reshape(-1, 4)
    assert np.isfinite(uv).all()
    assert np.all(no[:, 3] == 0)
    assert np.allclose(np.linalg.norm(no[:, :3] / 127.0, axis=1), 1.0, atol=0.008), k
    if r.get("mirrorRight"):
        assert mirrored_gateway(kit, k, r["mesh"])
        half = nv // 2
        assert np.array_equal(pts[:half] * [1, -1, 1], pts[half:])
        assert np.array_equal(no[:half] * [1, -1, 1, 1], no[half:])
        assert np.array_equal(uv[:half], uv[half:])
        assert np.array_equal(
            idx[: nf // 2].reshape(-1, 3)[:, [0, 2, 1]] + half,
            idx[nf // 2 :].reshape(-1, 3),
        )
        assert r["bounds"][1] == -r["bounds"][4] and r["bounds"][4] > 1050
    end = r["normalOffset"] + 4 * nv
    if "uv1Offset" in r:
        assert r["uv1Offset"] == end
        uv1 = np.frombuffer(buf, dtype="<f2", offset=end, count=nv * 2).reshape(-1, 2)
        assert np.isfinite(uv1).all() and not np.array_equal(uv, uv1)
        end += 4 * nv
    ranges.add((o, end))
    cur = 0
    for start, count, slot in r["groups"]:
        assert (
            cur == start
            and count > 0
            and count % 3 == 0
            and 0 <= slot < len(r["materials"])
        )
        cur += count
    assert cur == nf
cursor = 0
for o, e in sorted(ranges):
    assert o == cursor
    cursor = e
assert cursor == len(buf)
print(
    "Verified",
    len(ranges),
    "distinct buffers,",
    len(buf),
    "bytes,",
    len(meta),
    "keys,",
    len(set(catalog) & set(meta)),
    "structures,",
    sum(x.get("rig", False) for x in meta.values()),
    "single rigs.",
)
checks = collections.defaultdict(set)
for f in sorted(base.parent.glob("template-*.json")):
    rows = json.loads(f.read_bytes())["entries"]
    skins = matched = triangles = source = 0
    for e in rows:
        bp = e["structure"]
        assert bp in catalog and bp in meta
        assert meta[bp]["mesh"] == query(bp)[0]
        skin = e["skin"] + "|" + catalog[bp]["tag"]
        skins += e["skin"] != "None"
        use_skin = skin in meta and e.get("skinVariant") == 0
        matched += use_skin
        if "/Frontier/" in skin:
            assert use_skin
        key = skin if use_skin else bp
        mr = meta[key]
        source += mr["sourceTriangles"]
        triangles += mr["indices"] // 3
        checks[mr["mesh"]].add(key)
    print(
        f.name,
        len(rows),
        "instances",
        matched,
        "/",
        skins,
        "skin meshes",
        triangles,
        "/",
        source,
        "triangles",
    )
deltas = []
if "--all" in sys.argv[3:]:
    for key, row in meta.items():
        checks[row["mesh"]].add(key)
for m, keys in checks.items():
    loader = rig_model if meta[next(iter(keys))].get("rig") else preview_model
    pts, _, _, mats, _, _, uv = loader(kit, m)
    for k in keys:
        assert mats == meta[k]["materialPaths"]
        # Simplification keeps existing corners. Every resulting UV must
        # belong to the source mesh after half precision quantization.
        saved = np.frombuffer(
            buf, dtype="<u4", offset=meta[k]["uvOffset"], count=meta[k]["vertices"]
        )
        assert np.isin(saved, uv[:, :2].astype("<f2").view("<u4").ravel()).all()
        if "uv1Offset" in meta[k]:
            saved1 = np.frombuffer(
                buf, dtype="<u4", offset=meta[k]["uv1Offset"], count=meta[k]["vertices"]
            )
            pair = (saved.astype("<u8") << 32) | saved1
            orig = uv.astype("<f2").view("<u4").astype("<u8")
            assert np.isin(pair, (orig[:, 0] << 32) | orig[:, 1]).all()
        loc, rot, scale = meta[k]["relative"]
        full = (pts * scale) @ rot_matrix(rot).T + np.array(loc)
        bb = np.r_[full.min(0), full.max(0)]
        if k in catalog and (query(k)[0] or "").endswith("/CM_Wall_Large"):
            bb[2] -= 450
            bb[5] += 450
        if meta[k].get("mirrorRight"):
            bb[1], bb[4] = -max(abs(bb[1]), abs(bb[4])), max(abs(bb[1]), abs(bb[4]))
        deltas.append((float(np.abs(bb - meta[k]["bounds"]).max()), k))
vals = np.array([d for d, _ in deltas])
print(
    len(deltas),
    "displayed transforms compared with source geometry, absolute bounds delta in cm: median/p95/max",
    np.round(np.percentile(vals, [50, 95, 100]), 3),
)
for d, k in sorted(deltas, reverse=True)[:6]:
    print(round(d, 3), k)
