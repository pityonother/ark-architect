"""Match game-sorted template rows to source indices and then to actual world actors."""
from collections import defaultdict, deque
from math import acos, cos, degrees, dist, floor, isfinite, radians, sin
import json


def xyz(entry):
    return tuple(entry['loc'][k] for k in 'xyz')


def rpy(entry):
    return tuple(entry['rot'][k] for k in ('roll', 'pitch', 'yaw'))


def rotation_error(left, right):
    # A decoration placed flat on a floor may be reported at +/-90 pitch.
    # Roll and yaw are then not unique. Compare the orientations in SO(3).
    if left == right:
        return 0.
    def quaternion(angles):
        r, p, y = (radians(v) / 2 for v in angles)
        sr, sp, sy = sin(r), sin(p), sin(y)
        cr, cp, cy = cos(r), cos(p), cos(y)
        return (cr*sp*sy - sr*cp*cy, -cr*sp*cy - sr*cp*sy,
                cr*cp*sy - sr*sp*cy, cr*cp*cy + sr*sp*sy)
    dot = sum(a*b for a,b in zip(quaternion(left), quaternion(right)))
    return degrees(2*acos(min(1., abs(dot))))


def match_upload(source, ordered):
    """Don't use the post-upload array index as the input row number."""
    if len(source) != len(ordered):
        raise ValueError('游戏接收件数与输入文件不一致')
    def identity(e):
        shape = tuple(round(v, 3) for v in xyz(e) + rpy(e))
        return e['structure'], shape, bool(e['bIsFlipped']), e['variant']
    def skin(e):
        return (e['skin'], e['skinId'], e['skinVariant'],
                json.dumps(e['skinData'], sort_keys=True, ensure_ascii=False))
    exact = defaultdict(deque)
    by_pose = defaultdict(deque)
    for i, e in enumerate(source):
        key = identity(e)
        exact[key, skin(e)].append(i)
        by_pose[key].append(i)
    mapping = []
    used = set()
    for e in ordered:
        k = identity(e)
        for pool in (exact[k, skin(e)], by_pose[k]):
            while pool and pool[0] in used:
                pool.popleft()
            if pool:
                j = pool.popleft()
                break
        else:
            raise ValueError('游戏上传后改变了构件类型、翻转或位置，无法可靠对位')
        used.add(j)
        mapping.append(j)
    changes = [j for j, e in zip(mapping, ordered) if source[j] != e]
    return mapping, changes


def skin_parameters(entry, actor):
    """Keep class, cosmetic registration and VRT separate. None means unobserved."""
    ids = None
    if entry.get('skinId') and 'cosmeticId' in actor and 'cosmeticVariant' in actor:
        ids = (entry['skin']==actor['skin'] and entry['skinId']==actor['cosmeticId']
               and entry['skinVariant']==actor['cosmeticVariant'])
    def variants(strings):
        return [s for s in strings if isinstance(s,str) and s.startswith('VRT^')]
    requested = variants(entry.get('skinData',{}).get('stringParams') or [])
    vrt = None
    if requested and 'skinStrings' in actor:
        vrt = (entry['skin']==actor['skin'] and requested==variants(actor['skinStrings'])
               and (ids if entry.get('skinId') else True))
    return ids, vrt


def compare(rows, origin, actors, ids):
    """Consume each actor at most once. Keep position and skin verdicts separate."""
    if len(rows) != len(ids) or len(set(ids)) != len(rows):
        raise ValueError('构件编号映射有重复或缺漏')
    grid = defaultdict(list)
    for i, a in enumerate(actors):
        grid[a['cl'], *(floor(v / 4) for v in a['location'])].append(i)
    used = set()
    matched = []
    missing = []
    skins = []
    flipped = []
    paint = []
    variants = []
    registrations, skin_variants = [], []
    observed_ids = observed_vrt = 0
    observed_paint = observed_variants = 0
    dmax = amax = 0.0
    for e, source_id in zip(rows, ids):
        pos = tuple(x + y for x, y in zip(origin, xyz(e)))
        rot = rpy(e)
        if not all(map(isfinite, pos + rot)):
            raise ValueError('模板含无效坐标')
        x, y, z = (floor(v / 4) for v in pos)
        candidates = []
        for xx in range(x-1, x+2):
            for yy in range(y-1, y+2):
                for zz in range(z-1, z+2):
                    for i in grid.get((e['structure'], xx, yy, zz), ()):
                        if i in used:
                            continue
                        a = actors[i]
                        d, r = dist(a['location'], pos), rotation_error(a['rotation'], rot)
                        if d <= 0.1 and r <= 0.05:
                            # Coincident wall decorations can share position and class.
                            # Break exact ties using the observed skin metadata.
                            mis = sum(v is False for v in skin_parameters(e,a))
                            candidates.append((d, r, a['skin'] != e['skin'], mis, i))
        if not candidates:
            missing.append(source_id)
            continue
        d, r, wrong, _, i = min(candidates)
        used.add(i)
        a = actors[i]
        dmax, amax = max(dmax, d), max(amax, r)
        matched.append([source_id, a['name'], round(d, 6), round(r, 6)])
        if wrong:
            skins.append(source_id)
        reg, vrt = skin_parameters(e, a)
        if reg is not None:
            observed_ids += 1
            if not reg:
                registrations.append(source_id)
        if vrt is not None:
            observed_vrt += 1
            if not vrt:
                skin_variants.append(source_id)
        if a.get('flip') != e['bIsFlipped']:
            flipped.append(source_id)
        if 'colors' in a and e.get('colors'):
            observed_paint += 1
            if a['colors'] != e['colors']:
                paint.append(source_id)
        if 'variant' in a:
            observed_variants += 1
            if a['variant'] != e.get('variant','None'):
                variants.append(source_id)
    return dict(count=len(rows), actual=len(actors), matched=len(matched), missing=missing,
                unexpected=[a['name'] for i, a in enumerate(actors) if i not in used],
                observedCosmetics=observed_ids, cosmeticDifferences=registrations,
                observedSkinVariants=observed_vrt, skinVariantDifferences=skin_variants,
                maxPosition=dmax, maxDegrees=amax, pairs=matched, skinDifferences=skins,
                observedPaint=observed_paint, paintDifferences=paint, observedVariants=observed_variants,
                variantDifferences=variants, expectedSkins=sum(e['skin'] != 'None' for e in rows),
                flipDifferences=flipped)
