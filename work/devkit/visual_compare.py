"""Offline comparison of the workshop's instantiated parts and a PIE actor snapshot.

Inputs are local test data. No mesh data is exported. Positions, basis vectors and
the 8 source bounding-box corners are in Unreal centimetres. The corner distance
is a transform check, not a surface distance or an image-similarity percentage.
"""
import collections
import itertools
import math

import numpy as np


SWAP = np.eye(4)[[0, 2, 1, 3]]


def transform(location, angles, scale):
    """UE rotators export as (roll, pitch, yaw) in Unreal Python."""
    roll, pitch, yaw = np.radians(angles)
    sp, sy, sr = np.sin([pitch, yaw, roll])
    cp, cy, cr = np.cos([pitch, yaw, roll])
    t = np.eye(4)
    t[:3, :3] = np.array([
        [cp*cy, sr*sp*cy-cr*sy, -cr*sp*cy-sr*sy],
        [cp*sy, sr*sp*sy+cr*cy, -cr*sp*sy+sr*cy],
        [sp, -sr*cp, cr*cp],
    ]) * np.asarray(scale)
    t[:3, 3] = location
    return t


def points(bounds):
    """Use matching local points, even if a visible mesh is nearly symmetric."""
    lo, hi = np.reshape(bounds, (2, 3))
    return np.array([(*p, 1.) for p in itertools.product(*zip(lo, hi))]).T


def appearance_parts(rec, paths):
    look = rec['look']
    if not look:
        return []
    actor = SWAP @ np.reshape(rec['mat'], (4, 4)).T @ SWAP
    flip = np.diag([-1, 1, 1, 1]) if rec['entry']['bIsFlipped'] else np.eye(4)
    items = []
    for key, local, materials, label, box in look['parts']:
        matrix = np.eye(4)
        matrix[:3] = np.reshape(local, (3, 4))
        items.append((paths[key], actor @ flip @ matrix, box))
        # drawParts in skins/render.js draws a second door leaf when the
        # asset contains only one narrow leaf on the side of the door frame.
        if (look['tag']=='Door_Double' and len(look['parts'])==1
                and paths[key].startswith('/DollhouseDeluxe/')):
            ys = (matrix @ points(box))[1]
            radius = float(np.ptp(ys)) / 2
            if 36 <= radius <= 66 and abs(abs(float(ys.mean()))-radius) <= 13:
                items.append((paths[key], actor @ flip @ np.diag([1,-1,1,1]) @ matrix, box))
    return items


def distance(left, right, box):
    delta = (right - left) @ points(box)
    scales = np.linalg.norm(right[:3,:3], axis=0) / np.linalg.norm(left[:3,:3], axis=0)
    basis = [m[:3,:3] / np.linalg.norm(m[:3,:3], axis=0) for m in (left,right)]
    ang = np.degrees(np.arccos(np.clip(np.sum(basis[0]*basis[1], axis=0),-1,1)))
    return dict(corner=float(np.linalg.norm(delta[:3],axis=0).max()),
                pivot=float(np.linalg.norm((right-left)[:3,3])),
                scale=float(np.abs(scales-1.).max()), axis=float(ang.max()))


def measured_parts(s, origin):
    for c in s['visible']:
        asset = c['asset'].rsplit('.',1)[0]
        matrix = transform(*c['world'])
        matrix[:3,3] -= origin
        yield asset, matrix


def compare_parts(expected, observed):
    """Match each actual component at most once, including a second door leaf."""
    a, b = collections.defaultdict(list), collections.defaultdict(list)
    for path, matrix, box in expected:
        a[path].append((matrix, box))
    for path, matrix in observed:
        b[path].append(matrix)
    if not a or set(a)!=set(b) or any(len(a[k])!=len(b[k])for k in a):
        return None
    stats = []
    for k, pairs in a.items():
        if len(pairs)>6:
            raise ValueError('Too many indistinguishable components for exhaustive matching')
        choices = ([distance(m,r,box) for (m,box),r in zip(pairs,order)]
                   for order in itertools.permutations(b[k]))
        stats.extend(min(choices,key=lambda items:sum(v['corner'] for v in items)))
    return {k:max(t[k] for t in stats) for k in stats[0]}


def compare_snapshot(preview, actors, shapes, origin):
    """Return one row per requested skin. Missing actors are never matches."""
    keys={p[0] for r in preview if r['look']for p in r['look']['parts']}
    paths={}
    for path, mesh in shapes.items():
        k=mesh['key']
        if k in keys:
            if k in paths and path!=paths[k]:
                raise ValueError('Ambiguous source asset for mesh '+k)
            paths[k]=path
    actual={a['id']:a for a in actors}
    if len(actual)!=len(actors) or len({r['i']for r in preview})!=len(preview):
        raise ValueError('Duplicate structural row')
    out=[]
    for r in preview:
        i=r['i']
        e=r['entry']
        if e['skin']=='None':
            continue
        a=actual.get(i)
        if a and a['cl']!=e['structure']:
            raise ValueError('Mismatched structure class '+str(i))
        look=r['look'] or {}
        if a:
            assert math.dist([e['loc'][k]+v for k,v in zip('xyz',origin)],a['location'])<=0.1
        wanted=appearance_parts(r,paths)
        measured=list(measured_parts(a,origin)) if a else []
        result=compare_parts(wanted,measured)
        s=e['skinData']
        is_skin=bool(a and e['skin']==a['skin']
                     and e['skinId']==a['mod'] and e['skinVariant']==a['cosmetic'])
        match=bool(is_skin and s['stringParams']==a['strings']
                   and s['floatParams']==a['floats'] and s['nameParams']==a['extras']
                   and not s['objectParams'])
        out.append(dict(id=i,tag=look.get('tag',''),label=look.get('title',''),cosmetic=e['skinVariant'],
                        requested=s['stringParams'],found=a['strings'] if a else None,
                        appearance=is_skin,metadata=match,mesh=result is not None,
                        wanted=[p for p,*_ in wanted],observed=[p for p,*_ in measured],delta=result))
    return out


def summarize(rows):
    stats=dict(count=len(rows),skin=sum(r['appearance'] for r in rows),data=sum(r['metadata']for r in rows),
               models=sum(r['mesh']for r in rows),complete=sum(r['metadata'] and r['mesh'] for r in rows))
    for key in ('corner','pivot','scale','axis'):
        values=sorted(r['delta'][key] for r in rows if r['delta'] is not None)
        if values:
            stats[key]=dict(median=float(np.median(values)),p95=float(np.percentile(values,95)),maximum=values[-1])
    for n in (0.1,1,3,5,10):
        stats['within'+str(n)]=sum(r['mesh'] and r['delta']['corner']<=n for r in rows)
    return stats
