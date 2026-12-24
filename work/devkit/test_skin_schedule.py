"""Small, public-data-free controls for two distinct skin paths."""
import unittest

if __package__:
    from . import skin_schedule as plan
else:
    import skin_schedule as plan


def example(family, index=8, key='wall'):
    return dict(structure=key, skin='set'+str(family) if family else 'None',
                skinId=3 if family else 0, skinVariant=family,
                skinData={'stringParams': [f'VRT^{index}'] if family else []})


class Schedule(unittest.TestCase):
    def test_same_skin_slot_but_distinct_per_entry_data(self):
        data = {i: example(i%2+1, i+20) for i in range(12)}
        order = list(reversed(data))
        result, slots = plan.predict(data, order, set(), lambda *_: True)
        self.assertEqual([x.series for x in slots], [2])
        self.assertEqual([r[1].series for r in result.values()], [2]*12)
        self.assertEqual(result[0][2], ('VRT^20',))
        self.assertEqual(result[11][2], ('VRT^31',))

    def test_mixed_preapplied_and_unskinned(self):
        data = {0: example(0), 1: example(1), 2: example(2), 3: example(0)}
        result, chosen = plan.predict(data, data, {1}, lambda *_: True)
        self.assertEqual(result[0], ('bare', None, ()))
        self.assertEqual(result[1], ('build', plan.family(data[1]), ()))
        self.assertEqual(chosen, [plan.family(data[2])])
        self.assertEqual(result[3], ('menu', chosen[0], ()))
        no_menu, _ = plan.predict(data, data, {2}, lambda *_: True, ())
        self.assertEqual(no_menu[1], ('bare', None, ()))

    def test_priority_and_rejection_by_target(self):
        data = {0: example(1), 1: example(2, 4, 'box'), 2: example(0, 0, 'glass')}
        one, two, _ = map(plan.family, data.values())
        def valid(s, e):
            return e['structure'] in ({'wall'} if s.series == 1 else {'box', 'wall'})
        result, slots = plan.predict(data, [1, 2, 0], set(), valid, (one, two))
        self.assertEqual(result[1][1], two)
        self.assertEqual(result[0][1], one)
        self.assertIsNone(result[2][1])
        rev, _ = plan.predict(data, [1, 2, 0], set(), valid, tuple(reversed(slots)))
        self.assertEqual(rev[0][1], two)

    def test_hypothetical_candidates_are_order_sensitive(self):
        data = {0: example(1, 2, 'floor'), 1: example(2, 6, 'wall'), 2: example(3, 1, 'lamp')}
        generic, wall, lamp = [plan.family(r) for r in data.values()]
        allowed = {1: {'floor', 'wall'}, 2: {'wall'}, 3: {'lamp'}}
        def check(s, e):
            return e['structure'] in allowed[s.series]
        results = plan.order_study(data, [0, 1, 2], [generic, wall, lamp], check)
        by_choice = {tuple(t['choices']): t['errors'] for t in results}
        self.assertEqual(len(results), 64)
        self.assertEqual(by_choice[(2, 1, 3)], 0)
        self.assertEqual(by_choice[(1, 2, 3)], 1)
        self.assertEqual(by_choice[(2, 'template', 3)], 0)
        detailed = plan.order_study(data, (i for i in range(3)), [generic, wall, lamp],
                                    check, during=[1], detailed=True)
        self.assertEqual(len(detailed), 64)
        self.assertTrue(all([2, 'params', 1] in r['counts'] for r in detailed))
        self.assertEqual(next(r['errors'] for r in detailed if r['choices'] == [2, 1, 3]), 1)
        with self.assertRaises(ValueError):
            plan.order_study(data, [0, 1, 2], [wall, wall], check)

    def test_invalid_replay_and_optimistic_bound(self):
        data = {i:example(n) for i,n in enumerate([1, 2, 3, 4, 2, 2, 1, 0])}
        self.assertEqual(plan.variant_bound(data, 2),
                         dict(total=7, families=4, maximum=5, minimumRemaining=2))
        for order, subset, menu in [([1], set(), (None,)), (data, {9}, ()), (data, {}, (None,None))]:
            with self.assertRaises(ValueError):
                plan.predict(data, order, subset, lambda *_: True, menu)
        data[0]['skinData']['stringParams'] = []
        with self.assertRaises(ValueError):
            plan.variant_bound(data, 2)
