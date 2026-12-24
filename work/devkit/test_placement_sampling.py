"""Small standalone actor samples for the PIE recorder and its release boundary."""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys
import unittest
import tempfile
import time

HERE = Path(__file__).resolve().parent


def runtime():
    scope={}
    fake=SimpleNamespace(GameplayStatics=object(),PrimalStructureTemplate=object())
    with patch.dict(sys.modules,unreal=fake):
        for name in ('scene.py','finish_sequence.py'):
            src=(HERE/name).read_text('utf8')
            exec(compile(src,name,'exec'),scope)
    return scope


class Probe(unittest.TestCase):
    def test_released_or_replaced_tool_is_not_dereferenced(self):
        scope=runtime()
        seq=object.__new__(scope['FinishSequence'])
        seq.pace='quick'
        seq.record=dict(placedTemplate='HammerA', accepted=True, started=time.time())
        seq.plan=dict(ids=[93,11])
        seq.mapping=[1,0]
        class Disposed:
            def __getattribute__(self, key):
                raise AssertionError('attempt to dereference a released template')
        seq.tool=Disposed()
        def active(name):
            return SimpleNamespace(get_path_name=lambda:name, is_auto_skinning=True,
                skinned_indices=[1], skins_to_apply=[SimpleNamespace(custom_variant_id=48115)])
        for live in ([],[active('HammerB')]):
            seq.peek_at=0
            seq.sample_menu(live)
            self.assertNotIn('skinChecks',seq.record)
        t=active('HammerA')
        for visits in ([0],[0],[0,1]):
            t.skinned_indices=visits
            seq.peek_at=0
            seq.sample_menu([active('HammerB'),t])
        self.assertEqual([a['ids'] for a in seq.record['skinChecks']],[[11],[93]])

    def test_last_placement_is_only_an_excerpt(self):
        seq=object.__new__(runtime()['Test'])
        with tempfile.TemporaryDirectory() as folder:
            seq.folder=Path(folder)
            seq.record=dict(started=time.time())
            seq.plan=dict(ids=[11,62,93])
            seq.mapping=[2,0,1]
            seq.presses=1
            seq.base=(0.,0.,0.)
            seq.stage=2
            seq.progress={}
            seq.rows=[dict(structure='BP.Stone',skin='skin.A',skinVariant=48115,
                           skinData={'stringParams':[f'VRT^{i}']}) for i in range(3)]
            seq.ops=SimpleNamespace(is_valid=lambda a:True)
            seq.actor_record=lambda actor:dict(name=actor)
            seq.tool=SimpleNamespace(built_indices=[2,0],built_structures={0:'B',1:'C',2:'A'})
            seq.record_order()
            seq.record_order()
            last=seq.progress['lastPlaced']
            self.assertEqual((last['id'],last['stage'],last['built'],last['upload'],last['file']),
                             (93,3,1,0,2))
            self.assertEqual(last['wanted']['strings'],['VRT^2'])
            self.assertEqual(last['actor']['name'],'B')
            seq.tool.built_indices.append(1)
            seq.record_order()
            groups=[json.loads(x) for x in (seq.folder/'placement-events.jsonl').read_text('utf8').splitlines()]
            self.assertEqual([[a['id'] for a in group['entries']] for group in groups],[[62,93],[11]])
            self.assertEqual(seq.progress['lastPlaced']['id'],11)
            seq.tool.built_indices.sort()
            with self.assertRaisesRegex(ValueError,'顺序前缀'):
                seq.record_order()
