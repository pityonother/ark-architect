"""Recover Frontier's second UV stream and authentic region maps, offline.

Run python -B work/skins/frontier_colors.py after generating all-catalog.
No source assets, catalog records or existing mesh blobs are changed.
"""
import gzip
import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from geometry import mc, shrink
from sources import CACHE, KIT, ROOT, put, read

sys.path[:0] = [str(ROOT), str(ROOT / 'materials')]
import read as materials
from texture.decode import decode

OUT = CACHE / 'frontier-colors'
PREFIX = '/Game/Packs/Frontier/Structures/Frontier/'


class Replay(mc.Worker):
    def reduce(self, v, f, n, uv, want):
        # Reproduce geometry.model's UV0-only cost function, but carry both
        # UV streams through shrink's per-material vertex selection.
        return super().reduce(v, f, n, uv[:, :2], want)


def aligned(worker, package, shape, model):
    v, tri, groups, mats, _, normals, uv = mc.preview_model(KIT, package, paired_bounds=True)
    if uv.shape[1] != 4 or mats != shape['mats']:
        raise ValueError('UV2 or material bindings changed: ' + package)
    v, idx, groups, normals, uv = shrink(worker, v, tri, groups, normals, uv, shape['budget'])
    lo, hi = v.min(0), v.max(0)
    bounds = [round(float(x), 5) for x in (*lo, *hi)]
    if (len(v), len(idx), groups, bounds) != (
        model['vertices'], model['indices'], model['groups'], model['bounds']
    ):
        raise ValueError('stale shape metadata: ' + package)
    # Exact equality of the full packed stream checks every position, UV0,
    # triangle and normal. Never infer correspondence by nearest positions.
    xyz = np.rint(np.clip((v-lo) / np.maximum(.0001, hi-lo), 0, 1)*65535).astype('<u2')
    coords = np.clip(uv, -65000, 65000).astype('<f2')
    idx = idx.astype('<u2' if len(v) < 65536 else '<u4')
    normal = np.rint(np.clip(normals, -1, 1)*127).astype('i1')
    expected = xyz.tobytes() + coords[:, :2].tobytes() + idx.tobytes() + normal.tobytes()
    raw = gzip.decompress((CACHE / 'shape' / (shape['key'] + '.gz')).read_bytes())
    if expected != raw or not np.isfinite(coords).all():
        raise ValueError('vertex order or geometry differs: ' + package)
    return coords[:, 2:], idx


def save(data, suffix):
    stem = hashlib.sha256(data).hexdigest()[:26]
    dest = OUT / (stem + suffix)
    if not dest.exists() or dest.read_bytes() != data:
        temp = dest.with_suffix('.part')
        temp.write_bytes(data)
        temp.replace(dest)
    return stem


def color_map(package):
    # The independent alpha plane often contains zero even under a full
    # paint region. Keep RGB lossless and opaque to avoid premultiplication.
    image = decode(package, KIT).convert('RGB')
    buf = io.BytesIO()
    image.save(buf, 'WEBP', lossless=True, exact=True, method=3)
    if Image.open(io.BytesIO(buf.getvalue())).tobytes() != image.tobytes():
        raise ValueError('mask failed lossless decode: ' + package)
    return save(buf.getvalue(), '.webp'), image


def regions(image, uv, indices):
    # Use only high-confidence region interiors actually covered by this
    # mesh's UV islands. Channel order follows work/src/dye.js.
    coverage = Image.new('1', image.size)
    draw = ImageDraw.Draw(coverage)
    pix = np.floor(uv.astype('f4') * image.size).astype('i4')
    for points in pix[indices].reshape(-1, 6).tolist():
        draw.polygon(points, fill=1)
    m = np.asarray(image)[np.asarray(coverage)].astype('f4') / 255
    gbr, brg = m[:, [1, 2, 0]], m[:, [2, 0, 1]]
    weights = np.column_stack([m-gbr-brg, gbr*brg-m])
    return set(np.flatnonzero((weights >= .90).sum(0) >= 8).tolist())


def main():
    materials.ROOT = KIT / 'Projects/ShooterGame/Content'
    raw = (CACHE / 'all-catalog.json').read_bytes()
    cat = json.loads(raw)
    shapes = {s['key']: (p, s) for p, s in read(CACHE / 'all-shapes.json').items()}
    jobs = {}
    for a in cat['looks']:
        if cat['sets'][a['s']]['plugin'] != 'DevKit/Frontier':
            continue
        for key, _, ids in a['parts']:
            p, s = shapes[key]
            if not p.startswith(PREFIX):
                continue
            for start, count, slot in cat['models'][key]['groups']:
                mat = s['mats'][slot]
                if not mat.startswith(PREFIX):
                    continue
                tex = materials.chain(mat)[1].get('UV2_Colorization')
                if tex and tex.startswith(PREFIX):
                    jobs.setdefault(key, set()).add((start, count, ids[slot], tex))
    if not jobs:
        raise ValueError('no Frontier assets in the current skin catalog')
    OUT.mkdir(parents=True, exist_ok=True)
    models, masks, images = {}, {}, {}
    worker = Replay(keep_outline=True)
    try:
        for key, bindings in sorted(jobs.items()):
            p, s = shapes[key]
            uv, idx = aligned(worker, p, s, cat['models'][key])
            models[key] = save(gzip.compress(uv.tobytes(), mtime=0), '.gz') + '.gz'
            for start, count, material, tex in sorted(bindings):
                if tex not in images:
                    images[tex] = color_map(tex)
                name, image = images[tex]
                row = masks.setdefault(material, dict(mask=name, maskUV=1, maskXY=[1, 1], slots=[]))
                if row['mask'] != name:
                    raise ValueError('inconsistent material mask: ' + material)
                used = regions(image, uv, idx[start:start+count])
                row['slots'] = sorted(used.union(row['slots']))
    finally:
        worker.stop()
    result = dict(catalogHash=hashlib.sha256(raw).hexdigest(), models=models, materials=masks)
    put(OUT / 'index.json', result)
    print(len(models), 'aligned models,', len(masks), 'materials,', len(images), 'source masks')


if __name__ == '__main__':
    main()
