"""Pure-Python checks for the optional, read-only material trace."""
import copy
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

from types import SimpleNamespace as Bag


class Object:
    def __init__(self, name):
        self.name = name

    def get_path_name(self):
        return self.name

    def get_name(self):
        return self.name.rsplit('/', 1)[-1]


class Dynamic(Object):
    def get_editor_property(self, name):
        return {'parent': Object('Base_' + self.name)}[name]

    def get_texture_parameter_value(self, name):
        return {'ColorizationMask': Object('/textures/' + self.name)}[name]

    def get_vector_parameter_value(self, name):
        return {'Color0': Bag(r=.2, g=.3, b=.4, a=.5),
                'Color1': Bag(r=.5, g=.6, b=.7, a=1.)}[name]


def load_reader():
    unreal = types.ModuleType('unreal')
    unreal.GameplayStatics = unreal.PrimalStructureTemplate = unreal.StaticMeshComponent = object
    unreal.MaterialInstanceDynamic = Dynamic
    path = Path(__file__).with_name('cosmetic_trial.py')
    with patch.dict(sys.modules, unreal=unreal):
        env = {}
        exec(compile(path.read_text('utf8'), str(path), 'exec'), env)
    return env['read_materials']


def pair():
    materials = [Dynamic('T_Red_VT'), Dynamic('T_Green_VT'), Dynamic('Painted'), Object('Base'), None]
    part = Bag(static_mesh=Object('/mesh/Example'), is_visible=lambda: True,
               hidden_in_game=False, get_materials=lambda: materials)
    other = copy.copy(part)
    other.hidden_in_game = True
    actor = Bag(get_components_by_class=lambda _: [part, other],
                structure_colors=[97, 108, 0, 0, 0, 0])
    return actor, {'skin': '/pack/example'}


class TestMaterials(unittest.TestCase):
    def test_single_channels_only_and_missing_slots(self):
        read = load_reader()
        test = pair()
        original = copy.deepcopy(test[0].structure_colors)
        slots = read({1838: test, 42: (test[0], {'skin': 'None'})})
        self.assertEqual(len(slots), 5)
        self.assertEqual(slots[0]['dye'], 97)
        self.assertEqual(slots[1]['dye'], 108)
        self.assertEqual(slots[1]['rgba'], [.5, .6, .7, 1])
        self.assertEqual(slots[1]['parent'], 'Base_T_Green_VT')
        self.assertNotIn('region', slots[2])
        self.assertNotIn('parent', slots[3])
        self.assertIsNone(slots[4]['material'])
        self.assertEqual(test[0].structure_colors, original)

    def test_missing_parameter_keeps_other_samples(self):
        read = load_reader()
        test = pair()
        test[0].get_components_by_class(None)[0].get_materials()[0].name = 'T_Blue_VT'
        slots = read({1838: test})
        self.assertEqual(slots[0]['unavailable'], 'KeyError')
        self.assertEqual(slots[1]['region'], 1)
