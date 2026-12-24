"""Offline checks. The PIE runner is executed in its worker namespace, without launching UE."""

import copy
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch


HERE = Path(__file__).parent


def scope():
    ns = {}
    fake = NS(GameplayStatics=object(), PrimalStructureTemplate=object())
    with patch.dict(sys.modules, unreal=fake):
        for file in (
            "verdict.py",
            "scene.py",
            "finish_sequence.py",
            "unified_hammer.py",
        ):
            exec(compile((HERE / file).read_text("utf8"), file, "exec"), ns)
    return ns


def model():
    def entry(x, n):
        return dict(
            structure="/Game/Floor.Floor_C",
            loc=dict(x=x, y=0, z=0),
            rot=dict(pitch=0, yaw=0, roll=0),
            skin="/Example/One.One_C",
            skinId=0,
            skinVariant=0,
            skinData=dict(
                stringParams=[f"VRT^{n}"],
                floatParams=[],
                objectParams=[],
                nameParams=[],
            ),
        )

    return dict(dataVersion=1, entries=[entry(0, 1), entry(300, 2), entry(600, 3)])


class TestUnified(unittest.TestCase):
    def setUp(self):
        self.ns = scope()

    def test_one_series_including_local_class(self):
        m = model()
        validate = self.ns["_model"]
        self.assertEqual(validate(m), m)
        for key, value in (("skinId", 17), ("skinVariant", 100), ("skin", "None")):
            changed = copy.deepcopy(m)
            changed["entries"][-1][key] = value
            with self.assertRaises(ValueError):
                validate(changed)
        for r in m["entries"]:
            r.update(skinId=1375642, skinVariant=48121)
        self.assertEqual(validate(m), m)
        m["entries"][-1].update(skin="None", skinId=0, skinVariant=0)
        m["entries"][-1]["skinData"]["stringParams"] = []
        self.assertEqual(validate(m), m)

    def test_native_save_alignment_never_matches_on_skin(self):
        rows = model()["entries"]
        saved = copy.deepcopy(rows[::-1])
        for row in saved:
            row["loc"] = dict(x=120, y=row["loc"]["x"] - 100, z=6)
            row["rot"]["yaw"] = 90
        saved[0]["skinData"], saved[2]["skinData"] = (
            saved[2]["skinData"],
            saved[0]["skinData"],
        )
        order, yaw = self.ns["_saved_order"](rows, saved)
        self.assertEqual((order, yaw), ((2, 1, 0), 90))
        look = self.ns["_appearance"]
        self.assertEqual(sum(look(a) == look(saved[i]) for a, i in zip(rows, order)), 1)
        for invalid in (saved[:2], [saved[0], saved[1], saved[0]]):
            with self.assertRaises(ValueError):
                self.ns["_saved_order"](rows, invalid)

    def test_foreign_or_finished_world(self):
        cls = self.ns["UnifiedTrial"]
        probe = object.__new__(cls)
        a = NS(get_name=lambda: "a", structure_id=23, original_creation_time=12.0)
        b = NS(get_name=lambda: "a", structure_id=24, original_creation_time=19.0)
        probe.initializing = True
        probe.prior = {"built": {self.ns["_actor_signature"](a)}}
        with patch.object(self.ns["Test"], "structures", return_value=[a]) as live:
            self.assertEqual(probe.structures(), [])
            live.return_value = [b]
            with self.assertRaises(RuntimeError):
                probe.structures()
            probe.initializing = False
            live.return_value = [a, b]
            self.assertEqual(probe.structures(), [b])

    def test_locked_menu_stops_without_accept(self):
        probe = object.__new__(self.ns["UnifiedTrial"])
        probe.record = {"skinPicker": True}
        data = {
            "HasLoadedSkins": True,
            "HasTemplateSkins": True,
            "TemplateHasUnownedSkins": True,
            "AllSkinsBox": NS(get_children_count=lambda: 0),
        }
        probe.window = lambda name: NS(wc_get_property_value=data.get)
        probe.click = lambda *args: self.fail("must not click when locked")
        with self.assertRaisesRegex(RuntimeError, "未允许"):
            probe.choose()
        self.assertTrue(probe.record["menu"]["unowned"])
        self.assertNotIn("accepted", probe.record)

    def test_native_write_keeps_unrelated_and_uncertain_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "ShooterGame"
            dest = root / "Saved" / "StructureTemplates"
            dest.mkdir(parents=True)
            (root / "ShooterGame.uproject").touch()
            original = dest / "original.template"
            original.write_bytes(b"untouched")
            self.ns["U"].Paths = NS(
                convert_relative_path_to_full=str,
                project_dir=lambda: root,
                project_saved_dir=lambda: root / "Saved",
            )
            self.ns["T"] = NS(
                load_template=lambda path: Path(path).stem,
                export_template_to_string=lambda v: self.ns["json"].dumps(
                    dict(name=v, creator="ARK Architect", entries=[])
                ),
            )

            def save(name, author, description):
                (dest / (name + ".template")).write_bytes(b"new")
                return True

            tool = NS(save_interim_template=save)
            folder = Path(tmp) / "out"
            folder.mkdir()
            self.ns["_save_native"](folder, tool)
            self.assertEqual((folder / "native-return.template").read_bytes(), b"new")
            self.assertEqual(list(dest.iterdir()), [original])
            self.assertEqual(original.read_bytes(), b"untouched")
            with self.assertRaises(FileExistsError):
                self.ns["_save_native"](folder, tool)
            self.ns["T"].load_template = lambda path: "foreign"
            with self.assertRaisesRegex(ValueError, "身份不符"):
                self.ns["_save_native"](Path(tmp), tool)
            self.assertEqual(len(list(dest.iterdir())), 2)
            self.assertEqual(original.read_bytes(), b"untouched")


if __name__ == "__main__":
    unittest.main()
