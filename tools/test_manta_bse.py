"""Offline signed component checks. Run python -B tools/test_manta_bse.py."""

import unittest
from copy import deepcopy

from manta_bse import measure


class SignedScale(unittest.TestCase):
    def setUp(self):
        # Dollhouse Deluxe 4120 / 35, small box: X is reflected after the
        # mounting rotation. The source mesh has signed scale (1, 2, -2).
        base = [-1, 0, 0, 15, 0, 2, 0, 0, 0, 0, 2, 0]
        part = dict(asset="I1", base=base, matrix=[v * 1.5 for v in base])
        self.recipe = dict(parts=[part], bse=1.5)
        self.mesh = dict(
            asset="I1",
            local=[[22.5, 0, 0], [0, 180, 0], [1.5, 3, -3]],
            world=[[0, 0, 22.5], [0, -90, 0], [1.5, 3, -3]],
        )
        self.actor = dict(rotation=[0, 90, 0], visible=[self.mesh])

    def test_reflection_and_uniform_multiplier(self):
        r = measure(self.recipe, self.actor)
        self.assertTrue(r["geometryOK"])
        self.assertEqual(r["components"][0]["worldToBase"], [1.5] * 3)

    def test_equivalent_sign_decomposition(self):
        self.mesh["local"][1:] = [[0, 0, 0], [-1.5, 3, 3]]
        self.assertTrue(measure(self.recipe, self.actor)["geometryOK"])

    def test_bad_sign_is_detected_even_if_magnitudes_match(self):
        for frame in ("local", "world"):
            with self.subTest(frame=frame):
                actor = deepcopy(self.actor)
                actor["visible"][0][frame][2][2] = 3
                r = measure(self.recipe, actor)
                self.assertTrue(r["scaleOK"])
                self.assertFalse(r["geometryOK"])

    def test_unscaled_reflected_asset(self):
        for frame in ("local", "world"):
            self.mesh[frame][2] = [1, 2, -2]
        r = measure(self.recipe, self.actor)
        self.assertEqual(r["scaleStatus"], "unit")
        self.assertFalse(r["geometryOK"])

    def test_repeated_mesh_assignment_uses_signed_axes(self):
        part = deepcopy(self.recipe["parts"][0])
        part["base"][0] = 1
        part["matrix"][0] = 1.5
        self.recipe["parts"].append(part)
        other = deepcopy(self.mesh)
        other["local"][1:] = [[0, 0, 0], [1.5, 3, 3]]
        other["world"][1:] = [[0, 90, 0], [1.5, 3, 3]]
        self.actor["visible"].insert(0, other)
        self.assertTrue(measure(self.recipe, self.actor)["geometryOK"])


if __name__ == "__main__":
    unittest.main()
