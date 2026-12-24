"""Build a local, read-only ASA DevKit preview cache from uncooked .uasset files.

Tested on the Windows 101.4 DevKit. The cache stores the main structure mesh,
selected single-rig bind poses, and sampled Frontier skin meshes. There are
no textures, skin logic, animation or dynamic components. For local use only.
Run with Python 3, numpy, Node.js and the pinned meshoptimizer package.
"""

import sys
import argparse
import subprocess
import collections
import json
import functools
import struct
import ctypes as C
import re
from pathlib import Path
import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "snap"))
from catalog import Asset, metadata, i32, path_to_asset


def expand(data, offset, kit, *, max_bytes=750_000_000):
    method, codec, level, exp, n, size, total = struct.unpack_from(
        ">BBBBIQQ", data, offset + 8
    )
    if method == 0:
        if size != total - 64:
            raise ValueError("bad raw buffer")
        return data[offset + 64 : offset + total]
    if (
        method != 3
        or not 12 <= exp <= 28
        or not 0 < size < max_bytes
        or n != ((size - 1) >> exp) + 1
        or offset + total > len(data)
    ):
        raise ValueError((method, codec, level, exp, n, size, total))
    parts = struct.unpack_from(f">{n}I", data, offset + 64)
    if sum(parts) + 64 + n * 4 != total:
        raise ValueError("invalid sizes")
    oo = C.CDLL(
        str(
            kit
            / "Engine/Binaries/DotNET/UnrealBuildTool/runtimes/win-x64/native/oo2core.dll"
        )
    )
    dec = oo.OodleLZ_Decompress
    dec.restype = C.c_ssize_t
    dec.argtypes = [
        C.c_char_p,
        C.c_ssize_t,
        C.c_void_p,
        C.c_ssize_t,
        C.c_int,
        C.c_int,
        C.c_int,
        C.c_void_p,
        C.c_ssize_t,
        C.c_void_p,
        C.c_void_p,
        C.c_void_p,
        C.c_ssize_t,
        C.c_int,
    ]
    dest = C.create_string_buffer(size)
    pos = offset + 64 + n * 4
    for i, length in enumerate(parts):
        output = C.addressof(dest) + (i << exp)
        nout = min(1 << exp, size - (i << exp))
        chunk = data[pos : pos + length]
        if length == nout:
            C.memmove(output, chunk, nout)
        elif (
            dec(chunk, length, output, nout, 1, 0, 0, None, 0, None, None, None, 0, 3)
            != nout
        ):
            raise ValueError("cannot expand")
        pos += length
    return dest.raw


def attribute(blob, name, arity, bytesize, kind, typ, component=1):
    start = blob.find(name)
    if start < 0:
        raise ValueError("missing " + str(name))
    pos = start + len(name)
    itype, extent, num, channels, elem, sz, total = struct.unpack_from("<7i", blob, pos)
    if not (
        itype == kind
        and extent == arity
        and elem == arity
        and sz == bytesize
        and total == num * arity
        and channels >= 1
    ):
        raise ValueError((name, itype, extent, num, channels, elem, sz, total))
    return np.frombuffer(
        blob, dtype=typ, count=total * component, offset=pos + 28
    ).reshape(-1, arity * component)


def normalise(n):
    lengths = np.linalg.norm(n, axis=1, keepdims=True)
    return n / np.maximum(lengths, 1e-20)


def weld(points, index, tri, norm, uv):
    if (
        len(uv) != len(norm)
        or len(uv) != len(index)
        or not np.isfinite(uv).all()
        or np.abs(uv).max() > 65504
    ):
        raise ValueError("invalid source attributes")
    # Weld only corners with the same source vertex, texture coordinates and
    # normal after packing. UV islands and hard edges stay split.
    key = np.empty((len(index), 2 + uv.shape[1] // 2), dtype=np.uint32)
    key[:, 0] = index
    key[:, 1:-1] = (
        np.ascontiguousarray(uv, dtype="<f2").view("<u4").reshape(len(index), -1)
    )
    no = np.rint(np.nan_to_num(norm).clip(-1, 1) * 127).astype(np.int8).view(np.uint8)
    key[:, -1] = (
        no[:, 0].astype(np.uint32)
        + (no[:, 1].astype(np.uint32) << 8)
        + (no[:, 2].astype(np.uint32) << 16)
    )
    packed = key.view(f"V{key.shape[1] * 4}").reshape(-1)
    _, keep, remap = np.unique(packed, return_index=True, return_inverse=True)
    pts = points[index[keep]]
    f = remap[tri].astype(np.uint32)
    return pts, f, normalise(np.nan_to_num(norm[keep])), uv[keep]


def rawmesh(buf):
    pts = attribute(buf, b"Position \0", 1, 12, 1, "<f4", 3)
    idx = attribute(buf, b"VertexIndex\0", 1, 4, 4, "<i4").flatten()
    tri = attribute(buf, b"VertexInstanceIndex\0", 3, 4, 4, "<i4")
    grp = attribute(buf, b"PolygonGroupIndex\0", 1, 4, 4, "<i4").flatten()
    norm = attribute(buf, b"Normal\0", 1, 12, 1, "<f4", 3)
    uv = attribute(buf, b"TextureCoordinate\0", 1, 8, 2, "<f4", 2)
    # Each attribute set contains a common header followed by one
    # extent/stride/count and the payload per channel.
    uv_start = buf.index(b"TextureCoordinate\0") + len(b"TextureCoordinate\0")
    channels = struct.unpack_from("<i", buf, uv_start + 12)[0]
    if channels >= 2:
        uv1_header = uv_start + 28 + uv.nbytes
        if struct.unpack_from("<3i", buf, uv1_header) != (1, 8, len(uv)):
            raise ValueError("invalid second UV header")
        uv1 = np.frombuffer(
            buf, dtype="<f4", count=uv.size, offset=uv1_header + 12
        ).reshape(-1, 2)
        if not np.array_equal(uv, uv1):
            uv = np.column_stack((uv, uv1))
    if (
        tri.min() < 0
        or tri.max() >= len(idx)
        or idx.min() < 0
        or idx.max() >= len(pts)
        or len(tri) != len(grp)
        or not np.isfinite(pts).all()
    ):
        raise ValueError("invalid source data")
    faces = idx[tri]
    p0, p1, p2 = pts[faces].transpose(1, 0, 2)
    c = np.cross(p1 - p0, p2 - p0)
    orient = (norm[tri[:, 0]] * c).sum(axis=1).sum()
    if not orient or not np.isfinite(orient):
        orient = (p0 * c).sum()
    if orient < 0:
        tri = tri[:, [0, 2, 1]]
    v, f, n, uv = weld(pts, idx, tri, norm, uv)
    return v, f, grp, n, uv


def exports(a):
    d = a.data
    pos = d.index(b"/Game/") - 4
    pos += i32(d, pos) + 8
    pos += 28 + i32(d, pos + 16)
    ne, exp, ni, imp, end = struct.unpack_from("<5i", d, pos)
    if end == 0 and i32(d, 4) == -9:
        end = exp + ne * 112
    if (end - exp) % ne != 0 or not 88 <= (end - exp) // ne <= 152:
        raise ValueError("unrecognized export stride")
    for i in range(ne):
        off = exp + i * ((end - exp) // ne)
        t, _, _, outer, _, _, _, size, o = struct.unpack_from("<7iqq", d, off)
        yield (
            i + 1,
            a.read_name(off + 16),
            a.imports.get(t, (None, "", None))[1],
            outer,
            o,
            o + size,
        )


# These structures have one self-contained rig, unlike mounted catapults that
# depend on a second component attached to a moving socket. Bind pose only.
SINGLE_RIG = {
    "StructureTurretBaseBP_C",
    "StructureTurretBaseBP_BaseHeavy_C",
    "StructureTurretBaseBP_Heavy_C",
    "StructureTurretTek_C",
    "StorageBox_TekGenerator_C",
    "StorageBox_TekReplicator_C",
    "StorageBox_TekTransmitter_C",
    "StorageBox_TekShield_C",
}


def rig_component(kit, k):
    a = Asset(
        path_to_asset(
            kit / "Projects/ShooterGame/Content", k.split(".")[0]
        ).read_bytes()
    )
    for _, name, kind, _, lo, hi in exports(a):
        if kind != "SkeletalMeshComponent":
            continue
        m = a.parse("SkinnedAsset", "Object", lo, hi) or a.parse(
            "SkeletalMesh", "Object", lo, hi
        )
        if m:
            return (
                m.split(".")[0],
                *[
                    tuple(a.parse(field, "Struct", lo, hi) or [])
                    for field in (
                        "RelativeLocation",
                        "RelativeRotation",
                        "RelativeScale3D",
                    )
                ],
            )
    raise ValueError("missing skinned component")


def rig_model(kit, m):
    data = path_to_asset(kit / "Projects/ShooterGame/Content", m).read_bytes()
    a = Asset(data)
    # Verify the LOD0 entry against both AssetRegistry counts and section
    # header counts. Read the one-section 5.5/5.8 FSoftSkinVertex layout.
    nv = max(
        int(x)
        for x in re.findall(
            rb"Vertices\x00....([0-9]+)\x00", data[: a.header_size], re.S
        )
    )
    nf = max(
        int(x)
        for x in re.findall(
            rb"Triangles\x00....([0-9]+)\x00", data[: a.header_size], re.S
        )
    )
    if not (3 <= nv < 500000 and 1 <= nf < 500000):
        raise ValueError("bad reference mesh sizes")
    o = next(
        match.start() + 4
        for match in re.finditer(re.escape(struct.pack("<I", nv)), data)
        if match.start() > a.header_size and i32(data, match.start() - 21) == nf
    )
    q = data.index(struct.pack("<I", nf * 3), o + 136 * nv) + 4
    f = np.frombuffer(data, dtype="<u4", count=nf * 3, offset=q).reshape(-1, 3)
    if f.max() != nv - 1:
        raise ValueError("reference index mismatch")
    for stride in (136, 152):
        if o + stride * nv > q:
            continue
        pts = np.ndarray(
            (nv, 3), dtype="<f4", buffer=data, offset=o, strides=(stride, 4)
        )
        norm = np.ndarray(
            (nv, 3), dtype="<f4", buffer=data, offset=o + 36, strides=(stride, 4)
        )
        if (
            np.isfinite(pts).all()
            and np.abs(pts).max() < 2000
            and np.abs(norm).max() < 1.1
            and np.mean(np.abs(np.linalg.norm(norm, axis=1) - 1) < 1e-4) > 0.85
        ):
            break
    else:
        raise ValueError("unknown reference vertex stride")
    p0, p1, p2 = pts[f].transpose(1, 0, 2)
    c = np.cross(p1 - p0, p2 - p0)
    if np.sum(norm[f[:, 0]] * c) < 0:
        f = f[:, [0, 2, 1]]
    mult = np.asarray(
        a.parse("ScaleMultiplier", "Struct", default=[1, 1, 1]), dtype=np.float32
    )
    materials = [
        a.object_ref(i).split(".")[0]
        for i, v in a.imports.items()
        if v[0].startswith("Material")
    ]
    if len(materials) != 1:
        raise ValueError("multi-slot rig not supported")
    uv = np.ndarray(
        (nv, 2), dtype="<f4", buffer=data, offset=o + 52, strides=(stride, 4)
    )
    return (
        pts * mult,
        f,
        np.zeros(nf, dtype=np.int32),
        materials,
        None,
        normalise(norm / mult),
        uv,
    )


def slot_order(payload):
    name = b"ImportedMaterialSlotName\0"
    start = payload.rfind(name)
    if start < 0:
        return []
    pos = start + len(name)
    kind, extent, n, channels, elem, count = struct.unpack_from("<6i", payload, pos)
    if (kind, extent, channels, elem) != (6, 1, 1, 1) or n != count or count > 300:
        return []
    pos += 24
    slots = []
    for _ in range(count):
        length = i32(payload, pos)
        pos += 4
        if abs(length) > 1024:
            return []
        width = length if length >= 0 else -2 * length
        slots.append(
            payload[pos : pos + width]
            .decode("utf8" if length >= 0 else "utf-16-le")
            .rstrip("\0")
        )
        pos += width
    return slots


def read_skin(data):
    a = Asset(data)
    d = a.data
    p = d.index(b"/Game/") - 4
    p += i32(d, p) + 8
    sx = i32(d, p + 12)
    objs = []
    for j in range(i32(d, p + 8)):
        objs.append(a.read_name(sx))
        length = i32(d, sx + 16)
        sx += 20 + (length if length >= 0 else -2 * length)
    pos = a.header_size
    while (pos := a.field("Tag", "NameProperty", pos)) >= 0:
        tag = a.parse("Tag", "Name", pos)
        next_pos = a.field("Tag", "NameProperty", pos + 8)
        if next_pos < 0:
            next_pos = len(d)
        mpos = a.field("Mesh", "SoftObjectProperty", pos, next_pos)
        if mpos >= 0:
            mesh = objs[i32(d, mpos + 25)]
            loc, rot, scale, flip, root, rootrot = [
                a.parse(x, "Struct", mpos, next_pos)
                for x in (
                    "MeshLoc",
                    "MeshRot",
                    "MeshScale",
                    "FlipAxes",
                    "RootLoc",
                    "RootRot",
                )
            ]
            yield tag, mesh, loc, rot, scale, flip, root, rootrot
        pos = next_pos


def inspect_component(kit):
    root = kit / "Projects/ShooterGame/Content"

    @functools.lru_cache(maxsize=None)
    def query(bp):
        if not bp.startswith("/Game/"):
            return (None, None, None, None)
        data = path_to_asset(root, bp.split(".")[0]).read_bytes()
        a = Asset(data)
        values = list(query(metadata(data, "ParentClass")))
        for _, name, kind, _, lo, hi in exports(a):
            if name != "StructureMesh" or kind != "StaticMeshComponent":
                continue
            for j, key in enumerate(
                (
                    "StaticMesh",
                    "RelativeLocation",
                    "RelativeRotation",
                    "RelativeScale3D",
                )
            ):
                v = a.parse(key, "Object" if j == 0 else "Struct", lo, hi)
                if v is not None:
                    values[j] = v.split(".")[0] if j == 0 else tuple(v)
            break
        return tuple(values)

    return query


def rot_matrix(rot):
    # UE FPitch, Yaw, Roll, for local column vectors.
    pitch, yaw, roll = np.radians(rot)
    sp, sy, sr = np.sin((pitch, yaw, roll))
    cp, cy, cr = np.cos((pitch, yaw, roll))
    return np.array(
        [
            [cp * cy, sr * sp * cy - cr * sy, -(cr * sp * cy + sr * sy)],
            [cp * sy, sr * sp * sy + cr * cy, cy * sr - cr * sp * sy],
            [sp, -sr * cp, cr * cp],
        ]
    )


def preview_model(kit, mesh, *, paired_bounds=False, max_bytes=750_000_000):
    path = path_to_asset(kit / "Projects/ShooterGame/Content", mesh)
    data = path.read_bytes()
    a = Asset(data)
    limit = data.find(bytes.fromhex("b7756362"))
    if limit < 0:
        raise ValueError("missing MeshDescription compressed buffer")
    # Prefer a source description from this package over any thumbnail or duplicate.
    for p in re.finditer(bytes.fromhex("b7756362"), data):
        try:
            payload = expand(data, p.start(), kit, max_bytes=max_bytes)
            if b"Vertices\0" not in payload[:512]:
                continue
            pts, faces, groups, norm, uv = rawmesh(payload)
            break
        except (ValueError, struct.error) as exc:
            last = exc
    else:
        raise ValueError("unsupported mesh layout: " + str(locals().get("last", "")))
    scale = np.array(
        a.parse("BuildScale3D", "Struct", end=limit, default=[1, 1, 1]), np.float32
    )
    pts = pts * scale
    if np.prod(scale) < 0:
        faces = faces[:, [0, 2, 1]]
    ext = a.parse("BoxExtent", "Struct", end=limit)
    # Foliage may include another, larger Origin property in unrelated
    # components. The bounds record has a vector immediately before BoxExtent.
    start = None
    if paired_bounds and ext:
        end = a.field("BoxExtent", "StructProperty", a.header_size, limit)
        p = a.header_size
        while (p := a.field("Origin", "StructProperty", p, end)) != -1:
            start = p
            p += 16
    center = a.parse("Origin", "Struct", start=start, end=limit, default=[0, 0, 0])
    bounds_delta = 0
    if ext:
        lo = np.asarray(center) - ext
        hi = np.asarray(center) + ext
        bounds_delta = max(
            np.max(np.abs(pts.min(0) - lo)), np.max(np.abs(pts.max(0) - hi))
        )
    materials = []
    imported = {}
    p = a.header_size
    while (p := a.field("MaterialInterface", "ObjectProperty", p, limit)) != -1:
        m = a.parse("MaterialInterface", "Object", p, limit)
        slot = a.parse("ImportedMaterialSlotName", "Name", p, limit)
        if slot:
            imported[slot] = m.split(".")[0] if m else ""
        materials.append(m.split(".")[0] if m else "")
        p += 16
    if not 0 <= groups.min() <= groups.max() <= 511:
        raise ValueError("unrecognised material groups")
    materials += [""] * (int(groups.max()) + 1 - len(materials))
    order = slot_order(payload)
    if order and len(order) > groups.max() and all(slot in imported for slot in order):
        materials = [imported[slot] for slot in order]
    return (
        pts,
        faces,
        groups,
        materials,
        round(float(bounds_delta), 3),
        normalise(norm / scale),
        uv,
    )


class Worker:
    def __init__(self, *, keep_outline=False):
        self.keep_outline = keep_outline
        self.proc = subprocess.Popen(
            ["node", str(HERE / "reduce.mjs")] + (["--keep-outline"] if keep_outline else []),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    def stop(self):
        self.proc.stdin.close()
        return self.proc.wait()

    def reduce(self, v, f, n, uv, want):
        if len(f) <= want:
            return f, 0.0, False
        self.proc.stdin.write(
            struct.pack("<4I", len(v), f.size, want * 3, 3 + uv.shape[1])
        )
        self.proc.stdin.write(np.ascontiguousarray(v, dtype="<f4").tobytes())
        self.proc.stdin.write(np.ascontiguousarray(f, dtype="<u4").tobytes())
        self.proc.stdin.write(
            np.column_stack((n, uv)).astype("<f4", copy=False).tobytes()
        )
        self.proc.stdin.flush()
        n, err, sloppy = struct.unpack("<IfI", self.proc.stdout.read(12))
        if n % 3 or n > f.size:
            raise ValueError("bad simplified index count")
        result = np.frombuffer(self.proc.stdout.read(n * 4), dtype="<u4").reshape(-1, 3)
        if n and result.max() >= len(v):
            raise ValueError("invalid vertex index")
        return result if n else f, err, bool(sloppy)


def reduce_model(worker, v, f, g, n, uv, limit):
    indices = []
    vertices = []
    normals = []
    uvs = []
    groups = []
    nv = ni = 0
    worst = 0.0
    relaxed = False
    for slot, count in zip(*np.unique(g, return_counts=True)):
        q = f[g == slot]
        target = max(96, round(limit * count / len(f)))
        tris, err, bad = worker.reduce(v, q, n, uv, target)
        p = v[tris]
        c = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        keep = np.linalg.norm(c, axis=1) > 1e-6
        tris = tris[keep]
        if not len(tris):
            continue
        used, inv = np.unique(tris.reshape(-1), return_inverse=True)
        pts = v[used]
        t = inv.reshape(-1, 3)
        no = n[used].copy()
        missing = np.linalg.norm(no, axis=1) < 0.1
        if missing.any():
            accumulated = np.zeros_like(no)
            for j in range(3):
                np.add.at(accumulated, t[:, j], c[keep])
            no[missing] = normalise(accumulated[missing])
            no[np.linalg.norm(no, axis=1) < 0.1] = [0, 0, 1]
        worst = max(err, worst)
        relaxed |= bad
        groups.append([ni, t.size, int(slot)])
        indices.append(t + nv)
        vertices.append(pts)
        normals.append(no)
        uvs.append(uv[used])
        nv += len(pts)
        ni += t.size
    return (
        np.concatenate(vertices),
        np.concatenate(indices),
        groups,
        np.concatenate(normals),
        np.concatenate(uvs),
        round(worst, 5),
        relaxed,
    )


def mirrored_gateway(kit, key, mesh):
    """Verify the second gatepost component, including its transform, in the BP."""
    if not mesh.endswith("_GatewayLarge"):
        return False
    a = Asset(
        path_to_asset(
            kit / "Projects/ShooterGame/Content", key.split(".")[0]
        ).read_bytes()
    )
    for _, name, kind, _, lo, hi in exports(a):
        if name == "StaticMeshRight_GEN_VARIABLE" and kind == "StaticMeshComponent":
            return (
                (a.parse("StaticMesh", "Object", lo, hi) or "").split(".")[0] == mesh
                and a.parse("RelativeLocation", "Struct", lo, hi) == [0, 0, 1050]
                and not any(a.parse("RelativeRotation", "Struct", lo, hi) or [])
                and a.parse("RelativeScale3D", "Struct", lo, hi) == [1, -1, 1]
            )
    return False


def emit(
    file,
    pts,
    tri,
    groups,
    normals,
    uv,
    offset,
    rotation,
    scale,
    large=False,
    mirror_right=False,
):
    # Bake the component transform, never the template transform.
    mat = rot_matrix(rotation) * np.array(scale)
    pts = (pts @ mat.T + np.array(offset)).astype("<f4")
    normals = normalise(normals @ np.linalg.inv(mat))
    if np.linalg.det(mat) < 0:
        tri = tri[:, [0, 2, 1]]
    if large:
        normals = np.tile(normals, (4, 1))
        uv = np.tile(uv, (4, 1))
        # Base_Wall_Large has four visual children at these heights.
        tri = np.concatenate([tri + len(pts) * i for i in range(4)])
        groups = [
            [s + i * (tri.size // 4), c, m] for i in range(4) for s, c, m in groups
        ]
        pts = np.concatenate([pts + [0, 0, z] for z in (-450, -150, 150, 450)]).astype(
            "<f4"
        )
    return pack_geometry(file, pts, tri, groups, normals, uv, mirror_right)


def pack_geometry(file, pts, tri, groups, normals, uv, mirror_right=False):
    if mirror_right:
        # The two component origins lie on the Y=0 plane. Reflection reverses
        # orientation, so reverse the additional winding and reflect normals.
        mirror = np.array([1, -1, 1], dtype=np.float32)
        groups = groups + [[s + tri.size, c, m] for s, c, m in groups]
        tri = np.concatenate((tri, tri[:, [0, 2, 1]] + len(pts)))
        pts = np.concatenate((pts, pts * mirror)).astype("<f4")
        normals = np.concatenate((normals, normals * mirror))
        uv = np.tile(uv, (2, 1))
    if not np.isfinite(pts).all() or tri.min() < 0 or tri.max() >= len(pts):
        raise ValueError("bad output geometry")
    bounds = [round(float(x), 3) for x in np.r_[pts.min(0), pts.max(0)]]
    data = dict(
        offset=file.tell(),
        vertices=len(pts),
        indices=tri.size,
        bounds=bounds,
        groups=groups,
    )
    if mirror_right:
        data["mirrorRight"] = True
    file.write(pts.tobytes())
    file.write(tri.astype("<u4").tobytes())
    data["uvOffset"] = file.tell()
    uv = uv.astype("<f2")
    file.write(uv[:, :2].tobytes())
    data["normalOffset"] = file.tell()
    packed = np.zeros((len(normals), 4), dtype=np.int8)
    packed[:, :3] = np.rint(normals.clip(-1, 1) * 127).astype(np.int8)
    file.write(packed.tobytes())
    if uv.shape[1] == 4 and not np.array_equal(uv[:, :2], uv[:, 2:]):
        data["uv1Offset"] = file.tell()
        file.write(uv[:, 2:].tobytes())
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kit", type=Path, default=Path(r"C:\ADK101"))
    parser.add_argument(
        "--catalog", type=Path, default=HERE.parent / "snap/catalog.json"
    )
    parser.add_argument("--templates", type=Path, default=HERE.parent)
    parser.add_argument("--out", type=Path, default=HERE)
    parser.add_argument("--only-samples", action="store_true")
    parser.add_argument("--detail", type=float, default=1.0)
    args = parser.parse_args()
    if not 0.05 <= args.detail <= 8:
        parser.error("detail must be within 0.05..8")
    kit = args.kit.resolve()
    cat = json.loads(args.catalog.read_bytes())["classes"]
    entries = [
        e
        for f in args.templates.glob("template-*.json")
        for e in json.loads(f.read_bytes())["entries"]
    ]
    samples = collections.Counter(e["structure"] for e in entries)
    rigs = set()
    query = inspect_component(kit)
    requests = {}
    errors = {}
    for k in dict.fromkeys([*samples, *cat]):
        if args.only_samples and k not in samples:
            continue
        try:
            if not re.fullmatch(r"/Game/[\w /-]+\.\w+_C", k):
                raise ValueError("unsupported structure path")
            if k.split(".")[-1] in SINGLE_RIG:
                m, p, r, s = rig_component(kit, k)
                rigs.add(m)
            else:
                m, p, r, s = query(k)
            large = bool(m and m.endswith("/CM_Wall_Large"))
            if large:
                m = cat[k]["mesh"]
                if "WallSquare" not in m:
                    raise ValueError("unexpected large wall component")
            if (
                not m
                or m.endswith(("/Cube", "/SM_Sphere"))
                or m.split("/")[-1].startswith("CM_")
            ):
                raise ValueError("no standard visible static mesh")
            requests.setdefault(m, {}).setdefault(
                (p or (0, 0, 0), r or (0, 0, 0), s or (1, 1, 1), large), []
            ).append(k)
        except Exception as ex:
            errors[k] = str(ex)
    # Limit skin extraction to the two locally present DLCs in the reference
    # samples. Arbitrary external skins are never loaded from an input file.
    wanted = collections.defaultdict(collections.Counter)
    for entry in entries:
        skin = entry.get("skin", "")
        if (
            entry.get("skinVariant", 0) == 0
            and entry["structure"] in cat
            and re.fullmatch(
                r"/Game/Packs/Frontier/Structures/Frontier/Skins/StructureSkin_Tileset_Frontier(?:Glass)?\.StructureSkin_Tileset_Frontier(?:Glass)?_C",
                skin,
            )
        ):
            wanted[skin][cat[entry["structure"]]["tag"]] += 1
    skinmeta = {}
    for skin, tags in wanted.items():
        try:
            data = path_to_asset(
                kit / "Projects/ShooterGame/Content", skin.split(".")[0]
            ).read_bytes()
            for tag, m, p, r, s, flip, root, rootrot in read_skin(data):
                if tag not in tags:
                    continue
                key = skin + "|" + tag
                p = tuple(
                    (
                        rot_matrix(rootrot or [0] * 3) @ np.asarray(p)
                        + np.asarray(root or [0] * 3)
                    ).tolist()
                )
                if any(rootrot or []) and any(r):
                    raise ValueError("unsupported combined rotation")
                r = tuple(rootrot if any(rootrot or []) else r)
                requests.setdefault(m, {}).setdefault(
                    (p, r, tuple(s), False), []
                ).append(key)
                skinmeta[key] = flip
        except Exception as ex:
            errors[skin] = repr(ex)
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    worker = Worker()
    manifest = {}
    audit = {}
    fbin = out / "meshes.bin.tmp"
    try:
        with fbin.open("wb") as file:
            for index, (m, cases) in enumerate(requests.items()):
                keys = [k for group in cases.values() for k in group]
                if index % 40 == 0:
                    print(
                        f"{index}/{len(requests)} processed, {len(manifest)} classes",
                        flush=True,
                    )
                try:
                    v, f, g, mats, delta, n, uv = (
                        rig_model if m in rigs else preview_model
                    )(kit, m)
                    count = sum(samples[k] for k in keys)
                    cap = 860 if count >= 150 else 1350 if count >= 35 else 2100
                    if max(np.ptp(v, axis=0)) > 650:
                        cap = 3000
                    cap = round(cap * args.detail)
                    x, i, groups, normals, texcoords, err, bad = reduce_model(
                        worker, v, f, g, n, uv, cap
                    )
                    audit[m] = dict(
                        source=len(f),
                        preview=len(i),
                        uvBounds=np.round(
                            np.c_[uv.min(0), uv.max(0)].astype(np.float64), 5
                        ).tolist(),
                        error=err,
                        relaxed=bad,
                        sourceBoundsDelta=delta,
                        previewBoundsDelta=round(
                            float(
                                max(
                                    np.max(np.abs(x.min(0) - v.min(0))),
                                    np.max(np.abs(x.max(0) - v.max(0))),
                                )
                            ),
                            3,
                        ),
                    )
                    for (p, r, s, large), class_list in cases.items():
                        mirror_right = (
                            p == (0, 0, 1050)
                            and not any(r)
                            and s == (1, 1, 1)
                            and all(mirrored_gateway(kit, k, m) for k in class_list)
                        )
                        row = emit(
                            file,
                            x,
                            i,
                            groups,
                            normals,
                            texcoords,
                            p,
                            r,
                            s,
                            large,
                            mirror_right,
                        )
                        row.update(
                            mesh=m,
                            materials=[item.rsplit("/", 1)[-1] for item in mats],
                            materialPaths=mats,
                            relative=[p, r, s],
                            sourceTriangles=len(f),
                        )
                        if m in rigs:
                            row["rig"] = True
                        for k in class_list:
                            manifest[k] = (
                                {**row, "flipAxes": skinmeta[k]}
                                if k in skinmeta
                                else row
                            )
                except Exception as ex:
                    for k in keys:
                        errors[k] = repr(ex)
    finally:
        worker.stop()

    def save(name, value):
        tmp = out / (name + ".tmp")
        tmp.write_text(
            json.dumps(
                value, ensure_ascii=False, allow_nan=False, separators=(",", ":")
            ),
            encoding="utf8",
        )
        tmp.replace(out / name)

    fbin.replace(out / "meshes.bin")
    save("meshes.json", manifest)
    save("materials.json", {v["mesh"]: v["materialPaths"] for v in manifest.values()})
    save("audit.json", dict(audit=audit, errors=errors))
    miss = [k for k in samples if k not in manifest]
    print(
        f"{len(set(manifest) & set(cat))}/{len(cat)} cached, {len(set(manifest) & set(skinmeta))} skin transforms, {len(samples) - len(miss)}/{len(samples)} requested classes, {sum(v for k, v in samples.items() if k in manifest)}/{sum(samples.values())} instances."
    )
    for k in miss:
        print("Missing", k, errors.get(k, ""))
    return int(bool(miss))


if __name__ == "__main__":
    sys.exit(main())
