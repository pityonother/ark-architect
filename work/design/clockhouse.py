"""Derive the alternate build for LolsAtLance #212. Supply the original locally.
Indices in this file always refer to the original, unsorted Wikily JSON.
"""
from copy import deepcopy
from pathlib import Path
import argparse
import hashlib
import json


SOURCE = '85db65974c87659ae0fcb5b2e867bf82185141321224c58fa28c307da4ac589d'
HERE = Path(__file__).resolve().parents[1]
X, Y = -118.9435, -223.5829
SLOPES = [60, 548, 562, 407, 516, 440, 578, 171, 144, 539, 254]
FRAMES = [424, 180]
POSTS = [377, 141, 279, 396, 206, 172, 432]
STACK = [608, 609, 607, 610, 611, 612, 613, 614]  # bottom to top
CROSS = [345, 447, 253, 341, 542, 451, 247, 446, 344, 373, 340, 281]


def adjustments(original, repaired):
    """Keep selection groups synchronized with the actual diff and the source IDs."""
    groups = [
        dict(label='取消翻转', ids=SLOPES + FRAMES),
        dict(label='缩短立柱', ids=POSTS),
        dict(label='栏杆避让', ids=[100, 336]),
        dict(label='屋面接缝', ids=[487, 568] + CROSS + list(range(615, 627))),
        dict(label='水箱与承台', ids=STACK[:3] + [627]),
    ]
    ids = [i for group in groups for i in group['ids']]
    before = original['entries']
    changed = [i for i, v in enumerate(repaired['entries']) if i>=len(before) or v!=before[i]]
    if sorted(ids)!=changed:
        raise ValueError('调整分组未覆盖实际改动，无法发布')
    return groups


def repair(original, paths):
    t = deepcopy(original)
    if len(t['entries']) != 615 or t['creator'] != 'LolsAtLance':
        raise ValueError('预期为 #212 的原始文件')
    t.update(name='齿轮小屋 · 施工版',
             description='Wikily #212 / LolsAtLance · 双标高。调整翻转、屋面接缝、栏杆与烟囱支承，保留原皮肤。')
    rows = t['entries']

    def revise(i, cls=None, dy=0, dz=0, yaw=None):
        a = rows[i]
        if cls:
            a['structure'] = paths[cls+'_C']
        if dy:
            a['loc']['y'] += dy
        if dz:
            a['loc']['z'] += dz
        if yaw is not None:
            a['rot']['yaw'] = yaw

    def tile(donor, cls, x, y, z, yaw, dest=None):
        a = deepcopy(original['entries'][donor])
        if cls:
            a['structure'] = paths[cls+'_C']
        a.update(loc=dict(x=X+x, y=Y+y, z=z), rot=dict(pitch=0, yaw=yaw, roll=0), bIsFlipped=False)
        if dest is None:
            rows.append(a)
        else:
            rows[dest] = a

    for i in SLOPES + FRAMES:
        assert rows[i]['bIsFlipped']
        rows[i]['bIsFlipped'] = False
    for i in POSTS:
        revise(i, 'Pillar_Half_Stone' if i in (279, 396) else 'Pillar_Half_Wood',
               dz=75, yaw=-90 if i == 432 else None)

    # Keep the center of the ladder clear. Guard the adjacent hatch on the same level.
    tile(100, None, -300, 300, 950, 90, dest=100)
    revise(336, 'BP_Railing_Half_Wood', dy=-75)
    revise(487, 'StructureBP_Roof_Corner_Left_Inverted_Wood', dy=-75)
    revise(568, 'StructureBP_Roof_Corner_Right_Inverted_Wood', dy=75)

    # Each square of the original crossing used two overlapping roof planes.
    # Complementary triangles keep only the exterior envelope. Complete the
    # residual 150 cm wide strips at their true slope, using the same finish.
    slots = iter(CROSS)
    def roof(cls, x, y, z, yaw):
        tile(345, cls, x, y, z, yaw, next(slots, None))
    for a in (-1, 1):
        for b in (-1, 1):
            lr = 'Left' if a == b else 'Right'
            roof('StructureBP_Roof_Corner_'+lr+'_Inverted_Wood', 150*a, 225*b, 1800, 0 if a<0 else 180)
            lr = 'Right' if a == b else 'Left'
            roof('StructureBP_Roof_Corner_'+lr+'_Inverted_Wood', 225*a, 150*b, 1800, 90 if b<0 else -90)
    for d in (-1, 1):
        for sign in (-1, 1):
            for w in (75, 225):
                roof('BP_Roof_Half_Thatch', d*375, sign*w, 1950-w, -90 if sign>0 else 90)
                roof('BP_Roof_Half_Thatch', sign*w, d*375, 1950-w, 180 if sign>0 else 0)

    # The original first tank intersects roof #438. Reuse it inside the ground
    # floor against the rear wall, on foundation #112, clear of the ladder.
    # Place a level support on the existing eaves. Only the next two rings
    # need to move up. Keep the upper five actors at their exact original poses.
    tile(134, 'Thatch_Ceiling', -300, -750, 1500, 0)
    rows[608]['loc'] = dict(x=X-300, y=Y-150, z=455)
    rise = 1505 - original['entries'][609]['loc']['z']
    revise(609, dz=rise)
    revise(607, dz=rise/2)
    assert len(rows) == 628
    assert sum(a != b for a,b in zip(rows, original['entries'])) == 39
    assert all(rows[i] == original['entries'][i] for i in STACK[3:])
    assert all(rows[i]['loc'][k] == original['entries'][i]['loc'][k]
               for i in STACK[1:] for k in ('x','y'))
    assert all(all(a[k] == b[k] for k in ('skin', 'skinId', 'skinVariant', 'skinData', 'colors'))
               for a,b in zip(rows, original['entries']))
    return t


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source', type=Path)
    ap.add_argument('result', type=Path)
    args = ap.parse_args()
    raw = args.source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE:
        raise ValueError('输入与本次验证过的 #212 版本不一致')
    classes = json.loads((HERE/'collision/shapes.json').read_text('utf-8'))['classes']
    out = repair(json.loads(raw), {k.split('.')[-1]:k for k in classes})
    with args.result.open('x', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
