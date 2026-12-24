"""Unit tests use artificial classes, with opt-in local checks against the private original."""

import copy
from collections import Counter
import unittest

if __package__:
    from . import finish_plan as plan, finish_proof as proof, rose_study as base
else:
    import finish_plan as plan
    import finish_proof as proof
    import rose_study as base


class Controls(unittest.TestCase):
    def test_empty_class_is_not_empty_payload(self):
        row = dict(
            skin="/DollhouseDeluxe/A.A_C",
            skinId=1375642,
            skinVariant=48117,
            skinData=dict(
                stringParams=["VRT^59"],
                objectParams=[],
                nameParams=["np"],
                floatParams=[0.25],
            ),
        )
        original = copy.deepcopy(row)
        plan.reserve(row)
        self.assertEqual(proof.intent(row)[:3], ("None", 0, 0))
        self.assertEqual(proof.intent(row)[3], proof.intent(original)[3])
        for changes in (
            {"skinId": 0},
            {"skinVariant": 48119},
            {"skin": "None"},
            {"skinData": {"stringParams": []}},
        ):
            with self.assertRaises(ValueError):
                plan.reserve({**original, **changes})
        with self.assertRaises(ValueError):
            proof.canonical({"stringParams": []})

    def test_markers_only_change_designated_classes(self):
        other = dict(structure="/Game/Stone/Wall.Wall_Stone_C")
        self.assertFalse(plan.use_wood_marker(other))
        for name in plan.LABELS:
            row = dict(structure="/Game/X/Y." + name, bIsFlipped=True, colors=[3])
            self.assertTrue(plan.use_wood_marker(row))
            self.assertIn("Wood", row["structure"])
            self.assertFalse(plan.use_wood_marker(row))
            self.assertTrue(row["bIsFlipped"])
            self.assertEqual(row["colors"], [3])


@unittest.skipUnless(
    all((base.DEFAULT_PAIR / p).is_file() for p in ["01-base.json", "02-part.json"]),
    "private rose files not present",
)
class Local(unittest.TestCase):
    def test_whole(self):
        source = base.pristine(base.DEFAULT_PAIR)
        old = copy.deepcopy(source)
        j = plan.tiers(source, "verify")
        self.assertEqual(source, old)
        self.assertEqual(base.validate(j), 2148)
        self.assertEqual(
            [[sum(b.values()) for _, b in stage] for stage in j["waves"]],
            [[1518, 380], [201, 49]],
        )
        self.assertEqual(j["tiers"], [[2, 0], [2, 2]])
        expected = plan.study.original(source)
        n = Counter()
        for stage, (part, goals) in enumerate(
            zip(j["parts"], j["targets"], strict=True)
        ):
            ids = part["ids"]
            self.assertEqual(ids[0], [0, 603][stage])
            for i, e, g in zip(ids, part["template"]["entries"], goals, strict=True):
                self.assertEqual(g["skinData"], expected[i]["skinData"])
                self.assertEqual(
                    [
                        e[k]
                        for k in (
                            "rot",
                            "loc",
                            "skinData",
                            "colors",
                            "bIsFlipped",
                            "variant",
                        )
                    ],
                    [
                        g[k]
                        for k in (
                            "rot",
                            "loc",
                            "skinData",
                            "colors",
                            "bIsFlipped",
                            "variant",
                        )
                    ],
                )
                if g["skinVariant"] == 0:
                    self.assertEqual(g, e)
                    n["bare"] += 1
                if g["structure"] != e["structure"]:
                    self.assertIn("Wood", e["structure"])
                    self.assertEqual(g["skinVariant"], 48119)
                    n["marker"] += 1
                if e["skin"] != g["skin"]:
                    self.assertEqual(proof.intent(e)[:3], ("None", 0, 0))
                    n["blank"] += 1
        self.assertEqual(n, Counter(marker=96, bare=201, blank=1563))
        self.assertTrue(plan.RESERVED.issubset(set(j["parts"][1]["ids"])))
        self.assertTrue(plan.SEAMS.issubset(set(j["parts"][0]["ids"])))

    def test_mini(self):
        j = plan.miniature(base.pristine(base.DEFAULT_PAIR), "sample")
        self.assertEqual(base.validate(j), 18)
        rows = j["parts"][0]["template"]["entries"]
        self.assertTrue(
            all(
                e["skin"] == "None" and e["skinData"]["stringParams"] for e in rows[:17]
            )
        )
        self.assertEqual(rows[17]["skinVariant"], 48119)
        self.assertIn("Floor_Wood", rows[17]["structure"])
        self.assertEqual(
            Counter(e["skinVariant"] for e in j["targets"][0]),
            Counter({48115: 9, 48117: 6, 48121: 2, 48119: 1}),
        )


if __name__ == "__main__":
    unittest.main()
