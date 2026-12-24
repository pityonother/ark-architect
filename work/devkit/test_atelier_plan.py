"""Recipe checks are independent of a running DevKit or live player."""

import copy
import unittest
from unittest.mock import patch
from . import atelier_plan as p


class OneSeries(unittest.TestCase):
    def test_control_coverage(self):
        model = p.sample(mod=2, series=7301)
        self.assertEqual(len(model["entries"]), 21)
        self.assertEqual(len(p.check_spec(p.control(), model)), 12)
        self.assertEqual(
            {(r["skin"], r["skinId"], r["skinVariant"]) for r in model["entries"]},
            {(p.SKIN, 2, 7301)},
        )
        self.assertEqual(len({tuple(r["loc"].values()) for r in model["entries"]}), 21)

    def test_append_only(self):
        s = p.control()
        before = copy.deepcopy(s)
        t = p.sample()
        more, shifted = p.combine(s, p.control(), t)
        self.assertEqual(before, s)
        self.assertEqual(p.sample(), t)
        for row, n in zip(t["entries"], shifted["entries"]):
            tag = p.BY_CLASS[row["structure"]]
            self.assertEqual(more[tag][: len(before[tag])], before[tag])
            self.assertEqual(
                int(n["skinData"]["stringParams"][0].split("^")[1]),
                len(before[tag])
                + int(row["skinData"]["stringParams"][0].split("^")[1]),
            )

    def test_all_in_one(self):
        with patch.object(p, "reference_trial", side_effect=[p.control(), p.control()]):
            spec, model = p.both_sources(None)
        self.assertEqual(len(p.check_spec(spec, model)), 26)
        self.assertEqual(len({tuple(r["loc"].values()) for r in model["entries"]}), 43)
        self.assertEqual(len({r["skin"] for r in model["entries"]}), 1)
        model["entries"][-1]["skinData"]["stringParams"] = ["VRT^1"]
        with self.assertRaises(ValueError):
            p.check_spec(spec, model)

    def test_bounds(self):
        for v in ("VRT^0", "VRT^3", "VRT^-1"):
            t = p.sample()
            t["entries"][0]["skinData"]["stringParams"] = [v]
            with self.assertRaises(ValueError):
                p.check_spec(p.control(), t)


class AppearanceEvidence(unittest.TestCase):
    def test_material_parameters_are_not_just_parent_paths(self):
        from .atelier_verify import same_value

        values = p.surface_params(
            {
                "FloatParams": [{"Key": "UV Tiling", "Value": 4}],
                "ColorParams": [{"Key": "Color0", "Value": dict(R=1, G=0.5, B=0, A=1)}],
                "TextureParams": [
                    {
                        "Key": "AO Map",
                        "Value": {"ObjectPath": "/DollhouseDeluxe/Example.0"},
                    }
                ],
            }
        )
        self.assertEqual(
            values["TextureParams"]["AO Map"], "/DollhouseDeluxe/Example.Example"
        )
        self.assertTrue(same_value(4.000001, values["FloatParams"]["UV Tiling"]))
        self.assertFalse(same_value(None, 0))
        self.assertFalse(same_value("/Other.Map", values["TextureParams"]["AO Map"]))
        self.assertFalse(same_value([1, 0.4, 0, 1], values["ColorParams"]["Color0"]))
        with self.assertRaises(ValueError):
            p.external_path({"ObjectPath": "/NotTheProvider/Example.0"})

    def test_geometry_needs_more_than_vrt_or_model_name(self):
        from .atelier_verify import verify_components

        spec = p.control()["DecorBox_Small"][0][1]
        actual = [
            dict(
                asset=p.basic("Sphere"),
                local=[[42, 0, 0], [0, -90, 0], [0.62, 0.62, 0.62]],
            )
        ]
        self.assertTrue(verify_components(actual, spec, True))
        self.assertFalse(verify_components(actual, spec, False))
        actual[0]["local"][0][0] = 39
        self.assertFalse(verify_components(actual, spec, True))

    def test_repeated_mesh_must_match_two_different_components(self):
        from .atelier_verify import verify_components

        spec = p.control()["Wall"][1][1]
        actual = [
            dict(
                asset=p.basic("Cube"), local=[[0, 0, 0], [45, 0, 0], [0.2, 1.15, 1.15]]
            ),
            dict(
                asset=p.basic("Cube"), local=[[0, 0, 0], [0, 0, 0], [0.13, 2.98, 2.98]]
            ),
        ]
        self.assertTrue(verify_components(actual, spec, False))
        self.assertFalse(verify_components([actual[0], actual[0]], spec, False))
