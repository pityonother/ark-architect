"""Public synthetic tests for the independent Rose Palace controls."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace as NS
import unittest

if __package__:
    from . import rose_research as study
    from . import rose_wheel as wheel
else:
    import rose_research as study
    import rose_wheel as wheel


def fixture():
    def record(i):
        return dict(id=i, cl='test/DecorBox/Box_C', skin='skin', mod=1375642, cosmetic=48119,
                    kind='None', colors=[0]*6, strings=['VRT^13'], floats=[], extras=[], applied=True)
    rows = {i: dict(structure='test/DecorBox/Box_C', variant='None', colors=[], skin='skin',
                    skinVariant=48119, skinId=1375642,
                    skinData=dict(stringParams=['VRT^13'], floatParams=[], nameParams=[], objectParams=[]))
            for i in range(4)}
    rows[3].update(skin='None', skinVariant=0, skinId=0)
    actors = [record(i) for i in rows]
    actors[3].update(skin='None', applied=False, strings=[], mod=0, cosmetic=0)
    pose = [dict(id=i, cosmetic=48119, mesh=True, delta={'corner': .02}) for i in range(3)]
    return rows, actors, pose


class EvidenceChecks(unittest.TestCase):
    def test_turn_only_eight_caps(self):
        from unittest.mock import patch
        ids = {1516,1517,1518,1519,1631,1632,1633,1634}
        rows = {i: dict(rot=dict(pitch=0,roll=0,yaw=180),
                        structure='P.Pillar_Half_Stone_C', skinVariant=48115,
                        skinData=dict(stringParams=['VRT^42']), loc=dict(x=i,y=0,z=1))
                for i in ids | {0,1515,1635}}
        with patch.object(study, 'original', side_effect=deepcopy):
            self.assertEqual(study.design_rows(rows, {}), rows)
            actual = study.design_rows(rows, dict(design=study.TURNED))
            self.assertEqual({i for i in rows if actual[i]!=rows[i]}, ids)
            for i in ids:
                self.assertEqual(actual[i]['rot']['yaw'],0)
                actual[i]['rot']['yaw']=180
            self.assertEqual(actual,rows)
            with self.assertRaises(ValueError):
                study.design_rows(rows,dict(design='unknown'))
            rows[1516]['skinData']['stringParams']=['VRT^43']
            with self.assertRaises(ValueError):
                study.design_rows(rows,dict(design=study.TURNED))

    def test_each_failure_keeps_an_independent_count(self):
        rows, actors, pose = fixture()
        actors[0]['cosmetic'] = 48121
        actors[1]['strings'] = []
        pose[2]['delta']['corner'] = 12
        result = study.mark(rows, actors, pose)
        self.assertEqual(result['causes'], dict(series=1, params=1, geometry=1))
        self.assertEqual(result['boxes']['exact'], 0)
        self.assertEqual(result['all']['pose'], 2)
        self.assertEqual(result['dyeDifferences'], [])
        self.assertEqual(result['alteredBare'], [])

    def test_probe_only_translates_the_matching_desktop_instance(self):
        sample = dict(entries=[dict(loc=dict(x=1, y=-4, z=7), yaw=90, skin=1)])
        first = dict(i=105, entry=dict(loc=dict(x=-2, y=8, z=5), yaw=0, skin=1),
                     mat=[0]*12+[-2, 5, 8, 1], look={'n': 12})
        good = deepcopy(first)
        good['i'] = 108
        good['entry']['yaw'] = 90
        old = deepcopy(good)
        with self.assertRaises(ValueError):
            study.probe_reference(sample, [first])
        row, = study.probe_reference(sample, [first, good])
        self.assertEqual((row['i'], row['original']), (0, 108))
        self.assertEqual(row['mat'][12:], [1, 7, -4, 1])
        self.assertEqual(good, old)
        good['mat'][13] += 1
        with self.assertRaises(ValueError):
            study.probe_reference(sample, [good])

    def test_dyes_and_unskinned_matter(self):
        rows, actors, poses = fixture()
        actors[0]['colors'][1] = 5
        actors[3]['cosmetic'] = 48115
        result = study.mark(rows, actors, poses)
        self.assertEqual(result['dyeDifferences'], [0])
        self.assertEqual(result['alteredBare'], [3])
        self.assertEqual(result['boxes']['exact'], 3)
        actors[3] = actors[2]
        with self.assertRaises(ValueError):
            study.mark(rows, actors, poses)

    def test_coordinate_and_id_guards(self):
        p = dict(ids=[3], template=dict(entries=[dict(loc=dict(x=1, y=2, z=3))], snapOverrides=[0]))
        self.assertEqual(study.entries([p], [(0, 0, 200)])[3]['loc']['z'], 203)
        for parts, offsets in [([p, p], [(0, 0, 0)]*2), ([p], []), ([dict(p, ids=[])], [(0, 0, 0)])]:
            with self.assertRaises(ValueError):
                study.entries(parts, offsets)
        p['template']['entries'][0]['loc']['z'] = 6001
        with self.assertRaises(ValueError):
            study.entries([p], [(0, 0, 0)])
        with self.assertRaises(ValueError):
            study.garden_pair(dict(parts=[p]), 'bad')

    def test_tampered_stock_sequence_or_reused_parts_not_accepted(self):
        recipe = dict(waves=[[[True, {'StoneFloor': 2}], [False, {'StoneFloor': 1}]]])
        key = 'PrimalItemStructure_StoneFloor_C'
        stage = dict(ids=[7, 8, 9], materials={key: {'required': 3, 'before': 3, 'after': 0}},
                     stock=[dict(at=0, skin=True, supplies={key: 2}, builtIds=[7, 8], left={}),
                            dict(at=2, skin=False, supplies={key: 1}, builtIds=[9], left={})],
                     pressesAt=[dict(at=i, skin=i < 2, auto=True, paint=True) for i in range(3)])
        study.check_stock(recipe, stage, 0)
        for name, value in [('at', 1), ('skin', True), ('supplies', {key: 2}),
                            ('builtIds', [8]), ('left', {key: 1})]:
            bad = deepcopy(stage)
            bad['stock'][1][name] = value
            with self.assertRaises(ValueError):
                study.check_stock(recipe, bad, 0)
        stage['pressesAt'][1]['skin'] = False
        with self.assertRaises(ValueError):
            study.check_stock(recipe, stage, 0)

    def test_labels_require_same_study(self):
        for label in ('', 'native-corrected', 'wheel/abc', '../wheel', 'wheel.tmp'):
            with self.assertRaises(ValueError):
                study.evaluate({}, Path.cwd(), label, [], [])

    def test_local_pair_preserves_stock_if_present(self):
        folder = Path(__file__).parents[1]/'output/desktop/projects'
        source = dict(id='origin', parts=[], ledge=False)
        start = 0
        for name in ['01-base.json', '02-part.json']:
            if not (folder/name).is_file():
                self.skipTest('No stock pair installed')
            d = study.read(folder/name)
            end = start + len(d['entries'])
            source['parts'].append(dict(template=d, ids=list(range(start, end))))
            start = end
        keep = deepcopy(source)
        probe = study.menu_probe(source)
        self.assertEqual(len(probe['entries']), 17)
        self.assertEqual([sum(e['skinVariant'] == k for e in probe['entries']) for k in (48115, 48117, 48121)],
                         [9, 6, 2])
        self.assertEqual([e['skinData']['stringParams'] for e in probe['entries'][-2:]],
                         [['VRT^1'], ['VRT^13']])
        self.assertTrue(all(e['rot']['pitch'] == -90 for e in probe['entries'][-2:]))
        job = study.garden_pair(source, 'new')
        self.assertEqual(source, keep)
        self.assertEqual([len(p['ids']) for p in job['parts']], [1768, 380])
        self.assertEqual(job['how'], ['build', 'menu'])
        self.assertEqual(job['parts'][1]['ids'][0], 2066)
        self.assertEqual(study.entries(job['parts'], [(0, 0, 0)] * 2), study.original(source))
        job['parts'][0]['template']['entries'][0]['colors'].clear()
        self.assertEqual(source, keep)
        for make, sizes in [(study.lighting_pair, [1768, 380]), (study.facade_pair, [1498, 650]),
                            (study.frame_pair, [1560, 588]), (study.masonry_pair, [1065, 1083]),
                            (study.compact_five, [782, 449, 246, 291, 380])]:
            trial = make(source, 'test')
            self.assertEqual(source, keep)
            self.assertEqual([len(p['ids']) for p in trial['parts']], sizes)
            offsets = [study.rose.STEPS[i][2] for i in trial.get('anchors', [0, 8])]
            self.assertEqual(study.entries(trial['parts'], offsets), study.original(source))
            if trial.get('waves'):
                for n, wave in zip(sizes, trial['waves'], strict=True):
                    self.assertFalse(wave[-1][0])
                    self.assertEqual(sum(sum(w.values()) for _, w in wave), n)


class WheelChecks(unittest.TestCase):
    def test_never_send_an_ineligible_or_repeated_action(self):
        world, actions = object(), []
        state = NS(float_params=[], name_params=[], string_params=[], object_params=[])
        setting = NS(wheel_category=0, use_index=7400, disable_use=False, hide_from_ui=False,
                     client_side_only=True, use_string='[Skin Settings]')
        variant = NS(wheel_category=7400, use_index=10000, disable_use=False, hide_from_ui=False,
                     client_side_only=True, use_string='Variant: Default')
        pc = NS(set_multi_use_wheel_category=lambda *a: None)
        actor = NS(skin_persistent_data=state, get_world=lambda: world, targeting_team=1,
                   allow_structure_access=lambda p: True, has_applied_custom_cosmetic=lambda: True,
                   structure_skin_class=NS(get_path_name=lambda: 'skin'),
                   my_custom_cosmetic_structure_skin_id=1375642,
                   my_custom_cosmetic_structure_skin_variant_id=48119,
                   get_multi_use_entries=lambda p: [setting, variant],
                   client_multi_use=lambda p, k: actions.append(k))
        ref = NS(ops=NS(is_valid=bool), w=world, pawn=NS(targeting_team=1), pc=pc,
                 pairs={0: (actor, fixture()[0][0])})
        for entry, attr in [(setting, 'disable_use'), (variant, 'hide_from_ui'), (variant, 'client_side_only')]:
            old = getattr(entry, attr)
            setattr(entry, attr, not old)
            with self.assertRaises(ValueError):
                wheel.next_variant(ref, 0, 13)
            setattr(entry, attr, old)
        self.assertEqual(actions, [])
        with self.assertRaises(ValueError):
            wheel.next_variant(ref, 0, 13)
        self.assertEqual(actions, [10000])
        state.string_params = ['VRT^13']
        self.assertFalse(wheel.next_variant(ref, 0, 13))
        self.assertEqual(actions, [10000])


if __name__ == '__main__':
    unittest.main()
