"""Tests on synthetic observations, without loading Unreal or distributing any assets."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tools.hammer_pause import transitions, angles_match


def example(paused):
    rows = [dict(idx=i, ref=11-i, strings=['VRT^'+str(i % 2)]) for i in range(12)]
    events = [('start', 0, 5 if paused else 12)]
    for size in (5, 10, 12):
        events.append(('batch', size, 0 if paused else 12-size))
        if paused and size < 12:
            events.extend([('stop', size, 0), ('resume', size, min(5, 12-size))])
    log = [dict(at=k, event=event, ref='template', preview='preview', rows=list(rows),
                auto=event == 'batch', enabled=True, paint=True, skin=True, available=amount,
                built=list(range(n)), actors=[dict(name=str(i), skin='skin', strings=[]) for i in range(n)])
           for k, (event, n, amount) in enumerate(events)]
    return log, rows


class PauseAudit(unittest.TestCase):
    def test_continuous_and_interrupted(self):
        for paused in (True, False):
            log, rows = example(paused)
            timeline, built = transitions(log, 'build', paused, rows)
            self.assertEqual(built, list(range(12)))
            self.assertEqual(len(timeline), 8 if paused else 4)
            with self.assertRaises(ValueError):
                transitions(log, 'build', not paused, rows)
            with self.assertRaises(ValueError):
                transitions(log, 'menu', paused, rows)

    def test_rejects_lost_parameters_missing_indices_and_replaced_actors(self):
        for field, altered in [('ref', 'other'), ('rows', []), ('built', [0, 2, 1, 3, 4]),
                               ('actors', []), ('skin', False), ('available', 0), ('auto', True)]:
            with self.subTest(field=field):
                log, rows = example(True)
                log[3][field] = altered
                with self.assertRaises(ValueError):
                    transitions(log, 'build', True, rows)

    def test_wrapped_angles(self):
        self.assertTrue(angles_match(-270, 90))
        self.assertFalse(angles_match(0, 90))
        self.assertFalse(angles_match(float('nan'), 90))
