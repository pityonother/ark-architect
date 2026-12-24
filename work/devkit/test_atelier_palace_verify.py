"""Pure guard tests. None start a game or require the local run archives."""

from copy import deepcopy
import unittest

from . import atelier_palace_verify as v


def mesh(y=1.0):
    return dict(
        asset="DoorPanel",
        local=[[0, 0, 4.5], [0, 0, 180], [1, y, 0.96]],
        materials=["Glass"],
    )


def single():
    return dict(
        name="Floor_0",
        cl="Floor",
        structureId=104,
        created=9,
        location=[100, 150, 0],
        rotation=[0, 0, 0],
        flip=False,
        variant="None",
        colors=[0] * 6,
        skin=v.SKIN,
        cosmeticId=2,
        cosmeticVariant=7301,
        skinStrings=["VRT^4"],
        skinFloats=[],
        skinObjects=[],
        skinNames=[],
        visible=[mesh()],
        visibleMeshes=["DoorPanel"],
    )


class PlacementTests(unittest.TestCase):
    def test_snap_needs_parent_and_delta(self):
        first = dict(origin=[100, 500, 20], rotation=[0] * 3)
        second = dict(
            origin=[100, 500, 20],
            rotation=[0] * 3,
            snapped=True,
            snapParent="Level.Floor_0",
            anchor=1691,
            parentLocation=[100, 150, 0],
            preview=first["origin"],
        )

        def test(s):
            return v.seam(first, s, {0: single()}, [0] * 3)["passed"]

        self.assertTrue(test(second))
        for change in (
            dict(snapParent="Level.Other"),
            dict(snapped=False),
            dict(parentLocation=[101, 150, 0]),
            dict(origin=[100, 500.09, 20]),
            dict(rotation=[0, 0, 90]),
        ):
            self.assertFalse(test(dict(second, **change)))

    def test_ownership_and_single_click(self):
        stage = dict(
            menu=dict(hasTemplate=True, unowned=False),
            templateClicks=1,
            acceptClicks=1,
            selected=True,
            accepted=True,
        )
        self.assertTrue(v.menu_once(stage))
        for change in (
            dict(templateClicks=2),
            dict(acceptClicks=0),
            dict(actual=["Template Skins", "Other"]),
            dict(menu=dict(hasTemplate=True, unowned=True)),
            dict(accepted=False),
        ):
            self.assertFalse(v.menu_once(dict(stage, **change)))

    def test_actor_cannot_be_recreated(self):
        actor = single()
        self.assertTrue(v.same_object(actor, deepcopy(actor)))
        self.assertFalse(v.same_object(actor, dict(actor, structureId=105)))
        self.assertFalse(v.same_object(actor, dict(actor, created=10)))

    def test_double_doors_need_two_real_mirrored_leaves(self):
        spec = [dict(mesh="DoorPanel")]
        old = dict(visible=[mesh(), mesh(-1)], visibleMeshes=["DoorPanel", "DoorPanel"])
        new = dict(old, visible=list(reversed(old["visible"])))
        self.assertTrue(v.check_geometry(new, old, spec, "Door_Double"))
        for bad in ([mesh(), mesh()], [mesh()], [mesh(), mesh(-1), mesh(-1)]):
            self.assertFalse(
                v.check_geometry(dict(old, visible=bad), old, spec, "Door_Double")
            )

    def test_material_names_and_motion_are_distinct(self):
        ref = single()
        a = deepcopy(ref)
        a["visible"][0]["materials"] = ["World.MID_Glass_11"]
        self.assertTrue(v.same_visible(ref, a, True))
        a["visible"][0]["materials"] = ["World.MID_Metal_11"]
        self.assertTrue(v.same_visible(ref, a))
        self.assertFalse(v.same_visible(ref, a, True))
        a["visible"][0]["local"][0][1] += 10
        self.assertFalse(v.same_visible(ref, a))

    def test_bare_target_cannot_gain_a_theme(self):
        a = single()
        e = dict(
            structure=a["cl"],
            loc=dict(x=100, y=150, z=0),
            rot=dict(roll=0, pitch=0, yaw=0),
            bIsFlipped=False,
            variant="None",
            colors=[],
            skin="None",
            skinId=0,
            skinVariant=0,
            skinData=dict(
                stringParams=[], nameParams=[], objectParams=[], floatParams=[]
            ),
        )
        empty = dict(a, cosmeticId=0, cosmeticVariant=0, skin="None", skinStrings=[])

        def result(last):
            return v.row_result(
                0,
                1,
                ("Wall", "Wall", 0, 0, 0, None),
                e,
                e,
                [empty] * 3 + [last],
                dict(actor=empty, built=0),
                (0, 0),
                empty,
            )

        self.assertFalse(result(empty)["issues"])
        for wrong in (a, dict(empty, skinNames=["orphan"]), dict(empty, cosmeticId=2)):
            self.assertFalse(result(wrong)["parameters"])
            self.assertEqual(v.tally([result(wrong)])["unchanged"], 0)


if __name__ == "__main__":
    unittest.main()
