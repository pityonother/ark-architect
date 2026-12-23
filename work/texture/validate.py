"""Compare the local decoder's per-channel extrema with TextureSource metadata."""
import argparse
from collections import Counter
import struct
import sys

sys.dont_write_bytecode = True
import numpy as np
from decode import pixels, _tag, MAGIC, Asset, KIT


def compare(package, path):
    data = path.read_bytes()
    hdr = data[:data.index(MAGIC)].replace(b'/Temp/Untitled', b'/Game/Untitled', 1)
    asset = Asset(hdr)
    a = pixels(package)
    values = np.stack([a.min(axis=(0,1)), a.max(axis=(0,1))]).astype(np.float64)
    if a.dtype.kind != 'f':
        values /= np.iinfo(a.dtype).max
        # TextureSource statistics only linearize 8-bit sRGB.
        if a.dtype.itemsize == 1 and _tag(hdr, 'SRGB') == 'True':
            rgb = values[:, :3]
            if asset.parse('bUseLegacyGamma', 'Bool'):
                values[:, :3] = rgb ** 2.2
            else:
                values[:, :3] = np.where(rgb <= .04045, rgb / 12.92, ((rgb+.055) / 1.055)**2.4)
    stored = []
    for key in ['ColorMin','ColorMax']:
        tag = asset.field(key,'StructProperty')
        if tag < 0:
            return 'no extrema', None
        stored.append(struct.unpack_from('<4f', hdr, tag + 49))
    delta = np.max(np.abs(values - np.array(stored)[:, :a.shape[2]]))
    return ('match' if delta < 1e-4 else 'mismatch'), float(delta)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('folders', nargs='*', default=['PrimalEarth/Structures','ASA/CoreTextures/Customization'])
    args = ap.parse_args()
    root = KIT / 'Projects/ShooterGame/Content'
    result = Counter()
    for folder in args.folders:
        for path in (root / folder).rglob('*.uasset'):
            if not path.name.startswith(('T_', 'Swatch_')):
                continue
            with path.open('rb') as fh:
                if b'Texture2D\x00' not in fh.read(12000):
                    continue
            package = '/Game/' + path.relative_to(root).with_suffix('').as_posix()
            try:
                status, error = compare(package, path)
            except Exception as exc:
                status, error = 'unreadable', str(exc)
            result[status] += 1
            if status != 'match':
                print(status, error, package)
    print(result)
