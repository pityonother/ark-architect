"""A cosmetic class alone is not enough to count an observer-side result."""

import unittest
from . import atelier_network_verify as verify
from . import atelier_plan


class ControlChecks(unittest.TestCase):
    def test_visible_class_without_vrt(self):
        actual = dict(
            structureId=12,
            skin="same",
            cosmeticId=2,
            cosmeticVariant=7301,
            skinNames=[],
            skinFloats=[],
            skinObjects=[],
            skinStrings=[],
            visibleMeshes=["Cube"],
        )
        host = dict(actual, skinStrings=["VRT^3"], visibleMeshes=["Floor"])
        c = verify.compare(actual, verify.appearance(host), host)["checks"]
        self.assertTrue(c["skin"])
        for key in ["complete", "equalsHost", "params", "meshEqualsHost"]:
            self.assertFalse(c[key])

    def test_observer_identity(self):
        with self.assertRaises(ValueError):
            verify.indexed([{"structureId": 2}, {"structureId": 2}])
        with self.assertRaises(ValueError):
            verify.indexed([{"structureId": 0}])

    def test_saved_order_invariant_to_translation(self):
        def shape(n):
            return dict(structure="Stone", loc=dict(x=n * 300, y=1, z=0))

        a = verify.relative_keys([shape(i) for i in range(12)])
        b = verify.relative_keys([shape(18 - i) for i in range(12)])
        self.assertEqual(a, b[::-1])
        with self.assertRaises(ValueError):
            verify.relative_keys([shape(0)] * 12)

    def test_material_parameter_names(self):
        data = dict(
            FloatParams=[dict(Key="A, B", Value=0.7)], ColorParams=[], TextureParams=[]
        )
        self.assertEqual(
            atelier_plan.surface_params(data), {"FloatParams": {"A, B": 0.7}}
        )
        for key in ('a"b', "a)b", ",", " "):
            data["FloatParams"][0]["Key"] = key
            with self.assertRaises(ValueError):
                atelier_plan.surface_params(data)
