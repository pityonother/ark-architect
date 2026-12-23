"""Read the local Genesis_WP editor landscape collision arrays, without starting UE.
Raw .uassets, map and DevKit remain read-only. Output is a private local cache.
Requires Python 3.11+, numpy. Re-run from work with python -B terrain/extract.py.
"""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import struct
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "mesh"), str(HERE.parent / "snap")]
from mesh_cache import Asset, exports, i32

ROOT = Path("C:/ADK101/Projects/ShooterGame/Content")
LAND = "LandscapeHeightfieldCollisionComponent"


def scan(root):
    # Stream the name table / header. Avoid loading static meshes, HLODs or foliage.
    for directory, _, names in os.walk(root):
        for name in sorted(names):
            if not name.endswith(".uasset"):
                continue
            path = Path(directory) / name
            with path.open("rb") as handle:
                data = handle.read(32768)
            if b"LandscapeHeightfieldCollisionComponent\0" in data:
                yield path
            if b"LandscapeMeshCollisionComponent\0" in data:
                raise RuntimeError(f"XY-offset mesh collisions are not yet supported in {path}")


def components(path):
    data = path.read_bytes()
    a = Asset(data)
    parts = list(exports(a))
    areas = [n.rsplit("/", 1)[-1].removeprefix("Overworld") for n in a.names if "/DataLayers/Overworld" in n]
    if len(areas) != 1:
        raise ValueError(f"Unknown data layer {areas}")
    bulk = max(r[-1] for r in parts)
    if data.find(struct.pack("<q", bulk), 0, a.header_size) < 0:
        raise ValueError("Summary does not confirm bulk start")
    ((_, _, _, _, b, e),) = [r for r in parts if r[2] == "SceneComponent"]
    origin = np.asarray(a.parse("RelativeLocation", "Struct", b, e, [0]*3))
    scale = np.asarray(a.parse("RelativeScale3D", "Struct", b, e, [1]*3))
    if any(a.parse("RelativeRotation", "Struct", b, e, [0]*3)) or tuple(scale) != (100, 100, 180):
        raise ValueError("Unexpected Genesis transform")
    ((_, name, _, _, b, e),) = [r for r in parts if r[2] == "LandscapeStreamingProxy"]
    at = a.field("LandscapeSectionOffset", "StructProperty", b, e)
    sx, sy = struct.unpack_from("<ii", data, at + 49) if at >= 0 else (0, 0)
    for idx, label, cls, _, b, e in parts:
        if cls != LAND:
            continue
        size = a.parse("CollisionSizeQuads", "Int", b, e, 0)
        factor = a.parse("CollisionScale", "Float", b, e, 1)
        local = a.parse("RelativeLocation", "Struct", b, e, [0]*3)
        bx = a.parse("SectionBaseX", "Int", b, e, 0)
        by = a.parse("SectionBaseY", "Int", b, e, 0)
        if (size, factor) != (127, 1) or tuple(local) != (bx-sx, by-sy, 0):
            raise ValueError(f"Invalid transform {name} {label} {local} {bx-sx,by-sy} {size} {factor}")
        if any(a.parse("RelativeRotation", "Struct", b, e, [0]*3)) or a.parse("RelativeScale3D", "Struct", b, e, [1]*3) != [1]*3:
            raise ValueError("Collision component has an unrecognized transform")
        location = origin + np.array(local)*scale
        w = size+1

        def block(end_offset, dtype):
            flag, n, length, offset = struct.unpack_from("<IIIq", data, e-end_offset)
            if (flag not in (1, 0x40001) or n != w*w or length != n*np.dtype(dtype).itemsize
                    or offset < 0 or bulk+offset+length > len(data)):
                raise ValueError(f"Unknown external array in {label} {flag, n, length, offset}")
            return np.frombuffer(data, dtype=dtype, count=n, offset=bulk+offset).reshape(w, w)

        height = block(60, "<u2")
        layer = block(40, "u1")
        materials = a.parse("ComponentLayerInfos", "Array", b, e, [])
        visible = np.ones((w, w), bool)
        for j, obj in enumerate(materials):
            if obj and obj.endswith(".LandscapeVisibilityLayerInfo"):
                visible[layer == j] = False
        at = a.field("CachedLocalBox", "StructProperty", b, e)
        if at < 0:
            raise ValueError("Missing stored collision bounds")
        bounds = struct.unpack_from("<6d", data, at+49)
        diff = max(abs((int(height.min())-32768)/128 - bounds[2]),
                   abs((int(height.max())-32768)/128 - bounds[5]))
        if bounds[3:5] != (size, size):
            raise ValueError("Collision box does not match vertex spacing")
        yield areas[0], label, location, height.copy(), visible, diff


def collect(content, proxies):
    world = Asset((content/"Maps/Genesis/Genesis_WP.umap").read_bytes())
    ((_, _, _, _, b, e),) = [r for r in exports(world) if r[2]=="PrimalWorldSettings"]
    assert world.parse("bOverrideLongitudeAndLatitude", "Bool", b, e)
    gps = {k:world.parse(k, "Float", b, e) for k in ("LatitudeOrigin","LatitudeScale","LongitudeOrigin","LongitudeScale")}
    root = content/"__ExternalActors__/Maps/Genesis/Genesis_WP"
    sources = sorted(p for p in proxies) if proxies else sorted(scan(root))
    chunks = {}
    log = {"source":"Genesis_WP", "gps":gps, "samplesPerEdge":128, "quads":127, "scale":[100,100,180], "areas":{}}
    for path in sources:
        for area, label, loc, h, mask, diff in components(path):
            chunks.setdefault(area,[]).append((path.relative_to(root).as_posix(), label, loc, h, mask, diff))
    for area, parts in sorted(chunks.items()):
        locations = np.array([t[2] for t in parts])
        origin = locations.min(axis=0)
        offsets = (locations-origin)/[100,100,1]
        if np.max(np.abs(offsets[:,2])) > .001 or np.max(np.abs(offsets[:,:2]-np.rint(offsets[:,:2]))) > .0001:
            raise ValueError(f"Nonuniform origins in {area} {origin} {locations.max(axis=0)}")
        offsets = np.rint(offsets).astype(int)
        width,height = offsets.max(axis=0)[:2] + 128
        raw = np.zeros((height,width),"<u2")
        seen = np.zeros(raw.shape, bool)
        valid = np.ones(raw.shape, bool)
        seams = conflicts = 0
        ids = []
        for part,(x,y,_) in zip(parts,offsets):
            file,label,loc,h,mask,diff = part
            sel = np.s_[y:y+128,x:x+128]
            shared = seen[sel]
            seams += int(shared.sum())
            delta = shared & (raw[sel]!=h)
            conflicts += int(delta.sum())
            valid[sel] &= mask & ~delta
            raw[sel] = h
            seen[sel] = True
            ids.append([file,label,int(x),int(y)])
        valid &= seen
        # Sentinel/extreme values near the limit of the heightfield are
        # preserved in .npz. They are explicitly excluded from site ranking.
        a = {"proxies":len(set(p[0] for p in parts)), "components":len(parts),
             "origin":origin.tolist(), "width":int(width),"height":int(height),
             "seams":seams, "mismatched":conflicts,"seen":int(seen.sum()),
             "hiddenOrConflict":int((seen&~valid).sum()),"extremes":int((valid&((raw==0)|(raw==65535))).sum()),
             "boundsMismatch":sum(t[5]>.0001 for t in parts),"boundsMaxError":max(t[5] for t in parts)}
        np.savez(HERE/(area+".npz"), raw=raw, valid=valid, seen=seen, origin=origin)
        (HERE/(area+".sources.json")).write_text(json.dumps(ids),"utf-8")
        log["areas"][area]=a
        print(area, a, flush=True)
    (HERE/"verification.json").write_text(json.dumps(log,indent=2),"utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--content",type=Path,default=ROOT)
    ap.add_argument("--cached-list",action="store_true")
    args=ap.parse_args()
    proxies=[]
    if args.cached_list:
        root=args.content/"__ExternalActors__/Maps/Genesis/Genesis_WP"
        proxies=[root/name for name,_ in json.loads((HERE/"proxies.json").read_text("utf-8"))]
    collect(args.content, proxies)

