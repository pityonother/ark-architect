"""Generate a local, offline placement inspector. The files under data/ are private.

The reference geometry and measurements come from recorded actors in the given
SQLite file. Compressed display geometry is taken from the user's workstation
caches. No installed mod is opened by the browser.
"""
from pathlib import Path
import argparse
import base64
import gzip
import hashlib
import json
import shutil
import sqlite3
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'work'
sys.path.insert(0, str(WORK/'devkit'))
from visual_compare import transform
from placement_log import load, check, payload, write_view
import inspection_mesh


def encode(data):
    return base64.b64encode(data).decode('ascii')


class Models:
    def __init__(self):
        self.root = WORK/'output/skins/index'
        self.skins = load(self.root/'all-shapes.json')
        self.base = {}
        for obj in load(WORK/'mesh/meshes.json').values():
            self.base.setdefault(obj['mesh'], obj)

    def geometry(self, asset):
        key = asset.rsplit('.',1)[0]
        if key in self.skins:
            obj = self.skins[key]
            n, size = obj['vertices'], obj['indices']
            data = gzip.decompress((self.root/'shape'/(obj['key']+'.gz')).read_bytes())
            if len(data) != n*13+size*(2 if n<65536 else 4):
                raise ValueError('网格缓存格式不符 '+key)
            xyz = data[:6*n]
            idx = data[10*n:10*n+size*(2 if n<65536 else 4)]
            bounds = obj['bounds']
        elif key in self.base:
            obj = self.base[key]
            n, size = obj['vertices'], obj['indices']
            with (WORK/'mesh/meshes.bin').open('rb') as f:
                f.seek(obj['offset'])
                xyz = np.frombuffer(f.read(12*n), '<f4').reshape(n, 3)
                idx = np.frombuffer(f.read(size*4), '<u4')
            # The DevKit cache has already baked its relative component pose.
            # Undo exactly that transform; the inspector reapplies PIE's pose.
            loc, (p, y, r), scale = obj['relative']
            unbake = np.linalg.inv(transform(loc, (r,p,y), scale))
            pts = xyz @ unbake[:3,:3].T + unbake[:3,3]
            lo, hi = pts.min(axis=0), pts.max(axis=0)
            bounds = [round(float(v),6) for v in (*lo,*hi)]
            xyz = np.rint((pts-lo)/np.maximum(hi-lo,.000001)*65535).astype('<u2').tobytes()
            if np.linalg.det(unbake[:3,:3]) < 0:
                idx = idx.reshape(-1,3)[:,[0,2,1]].ravel()
            check(int(idx.max()) < n, '模型顶点下标异常')
            idx = idx.astype('<u2' if n<65536 else '<u4').tobytes()
        else:
            return None
        check(size % 3 == 0 and len(xyz)==6*n and max(np.frombuffer(idx,'<u2' if n<65536 else '<u4')) < n,
              '无效的网格 '+key)
        return [bounds, n, encode(xyz), encode(idx), obj['groups']]


def generate(path, dest, reference='five'):
    dest.mkdir(exist_ok=True, parents=True)
    data = dest/'data'
    data.mkdir(exist_ok=True)
    db = sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    files, unknown = {}, []
    def emit(asset,geom):
        key = hashlib.sha256(asset.encode('utf8')).hexdigest()[:20]
        files[asset] = key
        payload(data/(key+'.js'), 'mesh'+key, geom)
    try:
        names = [a for a, in db.execute('SELECT DISTINCT asset FROM mesh ORDER BY asset')]
        assets = ROOT/'outputs/ARK-Architect-V2/DevKit/inspector'
        if (assets/'mesh-paths.gz').is_file():
            inspection_mesh.resolve(assets,names,emit)
        packaged = len(files)
        if packaged<len(names):
            shapes = Models()
            for asset in names:
                if asset not in files:
                    geom = shapes.geometry(asset)
                    if geom:
                        emit(asset,geom)
                    else:
                        unknown.append(asset)
        summary = write_view(db,dest,reference,files,unknown)
        summary['desktopMeshes'] = packaged
    finally:
        db.close()
    src = WORK/'devkit/rose-map'
    for name in ('placements.html', 'placements.css'):
        shutil.copyfile(src/name,dest/('构件实录.html' if name.endswith('html') else name))
    subprocess.run(['node', '-e', "require('esbuild').buildSync({entryPoints:['devkit/rose-map/placements.js'],"
                    "outfile:process.argv[1],bundle:true,minify:true,format:'iife',target:'es2021',legalComments:'eof'})",
                    str((dest/'placements.js').resolve())], cwd=WORK, check=True)
    licenses = []
    for m in ('three','fflate','lucide'):
        p = WORK/'node_modules'/m
        f = next(p.glob('LICENSE*'))
        licenses.append(m+'\n'+f.read_text('utf8'))
    (dest/'licenses.txt').write_text('\n\n'.join(licenses),'utf8')
    return summary


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('db', type=Path)
    parser.add_argument('--reference', default='five')
    args=parser.parse_args()
    print(generate(args.db, args.db.parent, args.reference))
