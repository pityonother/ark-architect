"""Read local DevKit Texture2D source blocks. No package or editor writes.

decode('/Game/...') returns a PIL RGBA image in source orientation with no
gamma, normal-map, mask or alpha processing. It quantizes 16-bit integers to
8 bits and clips floating point values to [0, 1] before quantizing. Use
pixels() for the native bit depth. Atlas tiles follow increasing block Y.
"""
import io
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

_mesh_dir = str(Path(__file__).resolve().parents[1] / 'mesh')
if _mesh_dir not in sys.path:
    sys.path.insert(0, _mesh_dir)
from mesh_cache import Asset, expand, i32, path_to_asset

KIT = Path('C:/ADK101')
MAGIC = bytes.fromhex('b7756362')


def _tag(header, key):
    for m in re.finditer(key.encode('ascii') + rb'\x00(.{4})([ -~]{1,64})\x00', header, re.S):
        if i32(m[1], 0) == len(m[2]) + 1:
            return m[2].decode('ascii')
    return ''


def _values(asset, key):
    i = asset.header_size
    values = []
    while (i := asset.field(key, 'IntProperty', i)) >= 0:
        values.append(i32(asset.data, i+25))
        i += 29
    return values


def _delta(block):
    height, width, _ = block.shape
    # UE Delta restarts on strips of 32k source pixels, independently per tile.
    stride = max(1, 32768 // width)
    for y in range(0, height, stride):
        rows = block[y:y+stride]
        if rows.dtype.itemsize == 2:
            rows[1:] -= 0x8080
        np.cumsum(rows, axis=0, out=rows, dtype=rows.dtype)


def pixels(package, kit=KIT):
    """Read raw RGB(A) or single channel samples as an H x W x C array."""
    kit = Path(kit)
    p = path_to_asset(kit / 'Projects/ShooterGame/Content', package.split('.')[0])
    data = p.read_bytes()
    off = data.find(MAGIC)
    if off < 0:
        raise ValueError(f'no embedded source texture in {p.name}')
    # Many locally saved assets use a /Temp/Untitled package name. catalog.Asset
    # locates the package summary by looking for /Game/ at the same offset.
    header = data[:off].replace(b'/Temp/Untitled', b'/Game/Untitled', 1)
    asset = Asset(header)
    source_fmt = _tag(header, 'SourceFormat').replace('TSF ', '')
    compression = _tag(header, 'SourceCompression')
    if not source_fmt:
        source_fmt = next((s[4:] for s in asset.names if s.startswith('TSF_')), '')
    widths = _values(asset, 'SizeX')
    heights = _values(asset, 'SizeY')
    tiles = [(0, 0), *zip(_values(asset, 'BlockX'), _values(asset, 'BlockY'))]
    if (len(widths) != len(heights) or len(widths) != len(tiles)
        or len(set(widths)) != 1 or len(set(heights)) != 1
        or set(_values(asset, 'NumSlices')) - {1} or set(_values(asset, 'NumMips')) - {1}):
        raise ValueError(f'unsupported source layout: {p.name}')
    w, h = widths[0], heights[0]
    cols = max(x for x,y in tiles)+1
    rows = max(y for x,y in tiles)+1
    if not (w > 0 and h > 0 and w*h*cols*rows <= 64*1024*1024
            and cols*rows == len(set(tiles)) == len(tiles)
            and all(x >= 0 and y >= 0 for x, y in tiles)):
        raise ValueError(f'unsupported block grid: {p.name}')
    source = expand(data, off, kit)
    if compression in {'PNG','JPEG'} and source.startswith((b'\x89PNG\r\n\x1a\n', b'\xff\xd8\xff')):
        with Image.open(io.BytesIO(source)) as im:
            if im.size != (w*cols, h*rows):
                raise ValueError(f'source resolution does not match metadata in {p.name}')
            return np.asarray(im.convert('RGBA'))
    if compression not in {'UE Delta', 'None', 'Uncompressed'}:
        raise ValueError(f'unsupported compression {compression!r} in {p.name}')
    types = {'BGRA8':'u1','RGBA8':'u1','G8':'u1','G16':'<u2','RGBA16':'<u2',
             'RGBA16F':'<f2','RGBA32F':'<f4'}
    if source_fmt not in types or (source_fmt.endswith('F') and compression == 'UE Delta'):
        raise ValueError(f'unsupported format {source_fmt!r} in {p.name}')
    channels = 1 if source_fmt.startswith('G') else 4
    dtype = types[source_fmt]
    blocks = np.frombuffer(source, dtype=dtype).reshape(len(tiles), h, w, channels).copy()
    if compression == 'UE Delta':
        for block in blocks:
            _delta(block)
    result = blocks[0]
    if len(tiles) > 1:
        result = np.empty((h*rows, w*cols, channels), dtype=dtype)
        for tile, (x,y) in zip(blocks, tiles):
            result[y*h:(y+1)*h, x*w:(x+1)*w] = tile
    if source_fmt == 'BGRA8':
        result = result[:, :, [2,1,0,3]]
    return np.ascontiguousarray(result)


def decode(package, kit=KIT):
    a = pixels(package, kit)
    if a.dtype.kind == 'f':
        a = np.rint(np.clip(a.astype(np.float32), 0, 1) * 255).astype(np.uint8)
    elif a.dtype.itemsize == 2:
        a = ((a.astype(np.uint32) + 128) // 257).astype(np.uint8)
    if a.shape[2] == 1:
        return Image.fromarray(a[:, :, 0]).convert('RGBA')
    return Image.fromarray(a)


def resize_channels(image, size, filter=Image.Resampling.LANCZOS):
    """Resize packed masks without premultiplying RGB by the independent alpha."""
    return Image.merge(image.mode, [c.resize(size, filter) for c in image.split()])
