"""Generate the editor's static palette and inherited dye-region masks.

The DevKit 101.4 APrimalStructure::GetStructureColorForID routine uses
MasterDyeList[colorID - 1]. GetStructureColor accepts region indices 0..5.
No source packages are written. Rebuild from the same DevKit as catalog.json.
"""
import sys
sys.dont_write_bytecode = True
import json
import struct
from functools import cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'snap'))
from catalog import DEFAULT_ROOT, Asset, i32, path_to_asset, translations


def asset(path):
    return Asset(path_to_asset(DEFAULT_ROOT, path.split('.')[0]).read_bytes())


def srgb(x):
    x = min(1., max(0., x))
    return round(255 * (12.92*x if x <= .0031308 else 1.055*x**(1/2.4)-.055))


def palette():
    names = translations(DEFAULT_ROOT)
    data = asset('/Game/PrimalEarth/CoreBlueprints/COREMEDIA_PrimalGameData_BP')
    dyes = data.parse('MasterDyeList', 'Array')
    assert len(dyes) == len(set(dyes)) == 127
    yield dict(id=0, name='None', zh='原色', group='', hex='#ffffff', linear=[1,1,1])
    for index, path in enumerate(dyes, 1):
        item = asset(path)
        pos = item.field('DyeColor', 'StructProperty')
        assert pos >= 0 and i32(item.data, pos + 44) == 16
        linear = struct.unpack_from('<3f', item.data, pos + 49)
        desc = item.field('DescriptiveNameBase', 'StrProperty') + 25
        size = i32(item.data, desc)
        assert desc >= 25 and 1 < size < 96
        name = item.data[desc+4:desc+3+size].decode().removesuffix(' Coloring')
        zh = names[path.split('.')[0]].removesuffix('染料')
        group = path.split('.')[-1].split('_')[1]
        yield dict(id=index,name=name,zh=zh,group=group,
                   hex='#'+''.join(f'{srgb(v):02x}' for v in linear),
                   linear=[round(v,8) for v in linear])


@cache
def deltas(path):
    """Read indexed static byte array overrides in either UE tagged-property format."""
    a = asset(path)
    values = {}
    i = a.header_size
    while (i := a.field('AllowStructureColorSets','ByteProperty',i)) != -1:
        if i32(a.data,i+16) == 1:
            assert a.read_name(i+24) == 'None'
            slot, flag = i32(a.data,i+20), a.data[i+33]
        else:
            idx = a.data[i+24]
            assert idx in (0, 1) and i32(a.data,i+20) == 1
            slot, flag = i32(a.data,i+25) if idx else 0, a.data[i+25+4*idx]
        assert 0 <= slot < 6 and flag in (0,1)
        values[slot] = flag
        i += 26
    return values


def frontier_regions(skin):
    a = asset(skin)
    regions = {}
    pos = a.header_size
    while (pos := a.field('Tag','NameProperty',pos)) >= 0:
        tag = a.parse('Tag','Name',pos)
        pos += 25
        end = a.field('Tag','NameProperty',pos)
        q = a.field('ColorRegions','ArrayProperty',pos,end if end >= 0 else None)
        if q < 0:
            continue
        off = q + (37 if i32(a.data, q+16) == 1 else 33)
        assert i32(a.data,off) == 6
        flags = struct.unpack_from('<6i',a.data,off+4)
        assert set(flags) <= {0,1}
        mask = sum(b << i for i,b in enumerate(flags))
        assert regions.setdefault(tag,mask) == mask
    return regions


def dump(name, data):
    (HERE/name).write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf8')


if __name__ == '__main__':
    catalog = json.loads((HERE.parent/'snap/catalog.json').read_text('utf8'))['classes']
    dyes = list(palette())
    dump('palette.json',dyes)
    regions = {}
    skin_tags = {}
    for name in ['Frontier', 'FrontierGlass']:
        prefix = '/Game/Packs/Frontier/Structures/Frontier/Skins/StructureSkin_Tileset_' + name
        skin_tags[name] = frontier_regions(prefix)
    for p, cls in catalog.items():
        slots = {}
        for parent in [*reversed(cls.get('ancestry',[])), p]:
            if parent.startswith('/Game/'):
                slots.update(deltas(parent))
        # Distinguish a missing record from an explicit all-disabled mask.
        enabled = sum(flag << i for i,flag in slots.items()) if slots else None
        regions[p] = [enabled] + [tags.get(cls['tag']) for tags in skin_tags.values()]
    dump('regions.json',regions)
    print('palette',len(dyes)-1,'classes',len(regions),
          'region masks', [sum(row[k] is not None for row in regions.values()) for k in range(3)])
