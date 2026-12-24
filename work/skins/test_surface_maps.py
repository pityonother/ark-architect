"""Synthetic inputs only. Run from work with python -B skins/test_surface_maps.py."""
import unittest
from PIL import Image
from shaders import ShaderCache
from surface_maps import bind_surface, normal_pixels, surface_color


class MapCache:
    atlas = {}

    def image(self, path, role):
        return role + ':' + path


class Surfaces(unittest.TestCase):
    def test_bc5(self):
        img = Image.new('RGB', (2, 1), (128, 128, 0))
        img.putpixel((1, 0), (255, 255, 0))
        a, b = normal_pixels(img).getdata()
        self.assertEqual(a, (128, 128, 255))
        self.assertEqual(b, (218, 218, 128))

    def test_parent_and_overrides(self):
        parent = '/ArkitectsParadise/Materials/Flat/M_Glass'
        class Meta:
            def get(self, kind, path):
                if path == parent:
                    return {'defaults': {'Scalar': {'OpacityMin': .59, 'Roughness': .03},
                                          'Vector': {'GlassColor': [.2, .2, .2, 0]},
                                          'Texture': {'Diffuse': '/Never/Read'}}}
                return {'parent': parent, 'scalars': [
                    {'ParameterInfo': {'Name': 'Roughness'}, 'ParameterValue': .28}]}
        cache = ShaderCache(Meta())
        a = cache.mats[cache.material('/Test/Glass')]
        self.assertEqual((a['rough'], a['alpha'], a['color']), (.28, .59, [.2]*3))
        self.assertNotIn('map', a)
        self.assertEqual(cache.params(parent)[0]['roughness'], .03)

    def test_switches_and_slots(self):
        d = dict(switchuseaomap=False, aomap='/A/Map', normalmap='/A/Grain',
                 uvtiling=2, colorizationmask='/DollhouseDeluxe/Textures/T_Yellow_VT',
                 color4=[.6]*3, color5=[1,1,0])
        path = '/DollhouseDeluxe/Materials/Test'
        m = dict(kind='plain', map='Wood')
        bind_surface(MapCache(), m, path, d)
        surface_color(m, path, d)
        self.assertEqual((m['dyeSlot'], m['color']), (4, [.6]*3))
        self.assertNotIn('ao', m)
        self.assertEqual((m['norm'], m['normTile'], m['albedoTile']), ('normal:/A/Grain', 2, 2))
        self.assertEqual(m['kind'], 'local')

    def test_packed_and_scalar(self):
        m = dict(kind='local')
        bind_surface(MapCache(), m, '/ElvenStructureSkins/x', {'roughness':'/A/WoodORM'})
        self.assertEqual(m['orm'], 'channels:/A/WoodORM')
        self.assertEqual(m['ao'], m['orm'])
        m = dict(kind='local')
        bind_surface(MapCache(), m, '/Mod/x', {'roughnessmap':'/A/R','ao':'/A/White_N'})
        self.assertEqual(m['roughMap'], 'scalar:/A/R')
        self.assertNotIn('ao', m)


if __name__ == '__main__':
    unittest.main()
