"""Build the optional Genesis metal ocean platform preview from the local DevKit.

Run python -B mesh/ocean_platform.py from work before publishing. The base mesh,
texture and template libraries remain untouched. No collision proxies are drawn.
"""
import base64
import io
import json
import os
import sys
import tempfile
from pathlib import Path

import numpy as np
from mesh_cache import Asset, Worker, exports, pack_geometry, path_to_asset, preview_model, reduce_model, rot_matrix

WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'materials'))
import bake

BASE = '/Game/Genesis/Structures/OceanPlatform/'
# The package name is spelled Platfom in the original Genesis content.
BP = BASE + 'OceanPlatform_Wood/OceanPlatfom_Metal_BP'
KEY = BP + '.OceanPlatfom_Metal_BP_C'
DECK = BASE + 'OceanPlatform_Metal/SM_MetalSeaPlatform'
TANK = DECK + '_Ballast'
MATERIAL = BASE + 'OceanPlatform_Metal/MIC_MetalPlatform'


def components():
    asset = Asset(path_to_asset(bake.ROOT, BP).read_bytes())
    result = []
    for _, name, kind, _, lo, hi in exports(asset):
        if kind != 'StaticMeshComponent':
            continue
        mesh = (asset.parse('StaticMesh', 'Object', lo, hi) or '').split('.')[0]
        if mesh not in (DECK, TANK):
            continue
        loc, rot, scale = [asset.parse(k, 'Struct', lo, hi) or [v]*3 for k, v in
                           [('RelativeLocation', 0), ('RelativeRotation', 0), ('RelativeScale3D', 1)]]
        if scale != [1, 1, 1]:
            raise ValueError('Unexpected scale on ' + name)
        result.append(dict(name=name, mesh=mesh, loc=loc, rot=rot))
    for mesh in (DECK, TANK):
        poses = {(tuple(c['loc']), tuple(c['rot'])) for c in result if c['mesh'] == mesh}
        if len(poses) != 4 or len(result) != 8:
            raise ValueError('Expected four deck sections and four ballast components')
    return result


def load(worker, mesh):
    # The deck source description is 1,070,958,016 bytes in the local DevKit.
    v, f, g, mats, delta, n, uv = preview_model(
        bake.ROOT.parents[2], mesh, max_bytes=1_100_000_000 if mesh == DECK else 750_000_000)
    if mats != [MATERIAL] or delta > 1 or np.any(g != 0):
        raise ValueError('Unexpected material or source bounds on ' + mesh)
    print(mesh, len(f), 'triangles', len(v), 'vertices', flush=True)
    x, i, _, normals, coords, error, relaxed = reduce_model(
        worker, v, f, g, n, uv, 24000 if mesh == DECK else 1800)
    diff = max(np.abs(x.min(0)-v.min(0)).max(), np.abs(x.max(0)-v.max(0)).max())
    audit = dict(source=len(f), preview=len(i), error=error, relaxed=relaxed,
                 sourceBoundsDelta=delta, previewBoundsDelta=round(float(diff), 3))
    print(audit, flush=True)
    print('Source and reduced bounds', v.min(0), v.max(0), x.min(0), x.max(0), flush=True)
    if diff > 30 or len(i) > 100_000:
        raise ValueError('Simplification exceeded bounds or budget')
    return x, i, normals, coords, audit


def build():
    parts = components()
    worker = Worker(keep_outline=True)
    try:
        models = {m: load(worker, m) for m in (DECK, TANK)}
    finally:
        worker.stop()
    vs, fs, ns, uvs = [], [], [], []
    start = 0
    channels = max(m[3].shape[1] for m in models.values())
    for c in parts:
        x, i, normals, coords, _ = models[c['mesh']]
        mat = rot_matrix(c['rot']).T
        vs.append((x @ mat + c['loc']).astype('<f4'))
        ns.append(normals @ mat)
        uvs.append(coords if coords.shape[1] == channels else np.tile(coords, (1, 2)))
        fs.append(i + start)
        start += len(x)
    triangles = np.concatenate(fs)
    buf = io.BytesIO()
    row = pack_geometry(buf, np.concatenate(vs), triangles, [[0, triangles.size, 0]],
                        np.concatenate(ns), np.concatenate(uvs))
    row.update(mesh=DECK, materials=[MATERIAL.split('/')[-1]], materialPaths=[MATERIAL],
               sourceTriangles=sum(models[c['mesh']][-1]['source'] for c in parts),
               relative=[[0]*3, [0]*3, [1]*3], components=parts)
    surface = bake.bake(MATERIAL)
    if bake.errors or not all(surface.get(k) in bake.maps for k in ('map', 'norm', 'orm', 'mask')):
        raise ValueError('Incomplete deck textures ' + str(bake.errors))
    return dict(schema=1, key=KEY, model=row, binary=base64.b64encode(buf.getvalue()).decode(),
                definitions={MATERIAL: surface}, maps=bake.maps, audit={k: v[-1] for k,v in models.items()})


if __name__ == '__main__':
    data = build()
    out = WORK / 'output/ocean-platform.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf8', dir=out.parent, delete=False) as f:
        json.dump(data, f, separators=(',', ':'), allow_nan=False)
    os.replace(f.name, out)
    print(out, out.stat().st_size, data['model']['bounds'])
