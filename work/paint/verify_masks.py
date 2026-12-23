"""Inspect StructureKit masks and their UVs without loading the editor."""
import collections
import json
import re
import struct
import sys
from functools import cache
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent/'materials'))
from read import ROOT, asset, chain, i32, path_to_asset
from catalog import fname
from mesh.mesh_cache import exports
from texture.decode import _tag


@cache
def overrides(path):
    """The static-switch Value precedes ParameterInfo in both tagged formats."""
    a = asset(path)
    out = {}
    i = a.header_size
    while (i := a.field('Value', 'BoolProperty', i)) >= 0:
        j = a.field('ParameterInfo', 'StructProperty', i, i+50)
        if j >= 0 and a.parse('bOverride', 'Bool', j, j+220):
            key = a.parse('Name', 'Name', j, j+130)
            out[key] = a.parse('Value', 'Bool', i)
        i += 25
    return out


@cache
def defaults(path):
    a = asset(path)
    return {a.parse('ParameterName', 'Name', lo, hi): a.parse('DefaultValue', 'Bool', lo, hi, False)
            for _, _, t, _, lo, hi in exports(a) if t == 'MaterialExpressionStaticSwitchParameter'}


def switches(path):
    parents = chain(path)[0]
    merged = dict(defaults(parents[-1]))
    for parent in parents[-2::-1]:
        merged.update(overrides(parent))
    return merged


@cache
def texture_srgb(path):
    with path_to_asset(ROOT, path).open('rb') as f:
        value = _tag(f.read(50000), 'SRGB')
    if value not in ('True', 'False'):
        raise ValueError(f'Missing SRGB tag for {path}')
    return value == 'True'


@cache
def material_flags(path):
    """Return {'maskUV': 0|1, 'maskSRGB': bool} for a StructureKit material."""
    keys = chain(path)[1]
    mask = keys.get('Colorization') or keys.get('UV2_Colorization')
    flags = switches(path)
    return dict(maskUV=int(flags['Colorization_UV2']),
                maskSRGB=texture_srgb(mask) if mask else False)


class Graph:
    """Trace only the mask subgraph of the installed StructureKit masters."""
    def __init__(self, path):
        self.a = asset(path)
        self.nodes = {i: (t.removeprefix('MaterialExpression'), lo, hi)
                      for i, _, t, _, lo, hi in exports(self.a)}
        self.named = {self.a.parse('Name', 'Name', lo, hi): i
                      for i, (t, lo, hi) in self.nodes.items() if t == 'NamedRerouteDeclaration'}

    def inputs(self, index):
        a = self.a
        b = a.data
        t, lo, hi = self.nodes[index]
        links = {}
        for match in re.finditer(re.escape(fname(a.index['ExpressionInput'])), b[lo:hi]):
            pos = lo + match.start() - 20
            if pos >= lo and i32(b, pos+8) != a.index['StructProperty']:
                pos -= 4
            if pos < lo or i32(b, pos+8) != a.index['StructProperty']:
                continue
            links[a.read_name(pos)] = (i32(b, pos+49), i32(b, pos+53))
        if t == 'NamedRerouteUsage':
            j = a.field('Declaration', 'ObjectProperty', lo, hi)
            assert j >= 0
            links['Declaration'] = (i32(b, j+25), 0)
        return links

    def expression(self, index, port=0):
        a = self.a
        t, lo, hi = self.nodes[index]
        links = self.inputs(index)
        def arg(key):
            return self.expression(*links[key])
        if t == 'NamedRerouteUsage':
            return arg('Declaration')
        if t == 'NamedRerouteDeclaration':
            return arg('Input')
        if t == 'TextureSampleParameter2D':
            assert a.parse('ParameterName', 'Name', lo, hi) in ('Colorization', 'UV2_Colorization')
            switch = links['Coordinates'][0]
            _, start, end = self.nodes[switch]
            assert a.parse('ParameterName', 'Name', start, end) == 'Colorization_UV2'
            for key, uv in [('A', 1), ('B', 0)]:
                typ, start, end = self.nodes[self.inputs(switch)[key][0]]
                assert typ == 'TextureCoordinate'
                assert a.parse('CoordinateIndex', 'Int', start, end, 0) == uv
            return 'rgb'
        if t == 'Constant3Vector':
            pos = a.field('Constant', 'StructProperty', lo, hi)
            assert pos >= 0 and struct.unpack_from('<3f', a.data, pos+49) == (1., 0., 1.)
            return 'magenta'
        if t == 'MaterialFunctionCall':
            assert 'BreakOutFloat3Components' in a.parse('MaterialFunction', 'Object', lo, hi)
            assert arg('Input') in ('rgb', 'magenta')
            return 'rgb'[port]
        if t == 'Saturate':
            return 'sat(' + arg('Input') + ')'
        if t in ('Multiply', 'Subtract'):
            return '(' + arg('A') + ('*' if t == 'Multiply' else '-') + arg('B') + ')'
        raise ValueError(f'Unsupported expression {index} {t}')


def verify():
    prefix = '/Game/ASA/CoreMaterials/MasterMaterials/MM_StructureKit_'
    for kind in ['Tek', 'Metal', 'Frontier', 'Glass', 'A', 'Adobe', 'Thatch']:
        graph = Graph(prefix + kind)
        results = [graph.expression(graph.named['Region ' + hue + ' Mask'])
                   for hue in ['Red', 'Green', 'Blue', 'Cyan', 'Magenta', 'Yellow']]
        assert results == ['sat(((r-g)-b))', 'sat(((g-r)-b))', 'sat(((b-r)-g))',
                           'sat(((g*b)-r))', 'sat(((r*b)-g))', 'sat(((r*g)-b))']
        source = graph.expression(graph.named['Model Colorization Map'])
        assert source == ('magenta' if kind == 'Glass' else 'rgb')
        if kind == 'Glass':
            mul = graph.inputs(graph.named['Model BaseColor'])['Input'][0]
            color = graph.inputs(mul)['A'][0]
            _, lo, hi = graph.nodes[color]
            assert graph.a.parse('ParameterName', 'Name', lo, hi) == 'Color4'
        print(kind, source, ' '.join(results))
    definitions = json.loads((HERE.parent/'materials/library.json').read_text('utf8'))['definitions']
    summary = collections.Counter()
    for path, record in definitions.items():
        master = record['master']
        if not master.startswith('MM_StructureKit_') or master == 'MM_StructureKit_Glass':
            continue
        flags = material_flags(path)
        assert switches(path)['IsColorized']
        summary[(master, flags['maskUV'], flags['maskSRGB'])] += 1
    print('Material instances', sum(summary.values()))
    for (master, uv, srgb), count in sorted(summary.items()):
        print(master, 'UV'+str(uv), 'sRGB' if srgb else 'linear', count)


if __name__ == '__main__':
    verify()
