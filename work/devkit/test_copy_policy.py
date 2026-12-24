"""Protection of the native reference and of unskinned structures in the PIE trial."""
import csv
from io import StringIO
import unittest
from unittest.mock import patch

if __package__:
    from . import copy_policy as cp
else:
    import copy_policy as cp


class PlanInput(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ids=[list(range(1691)),list(range(1691,2148))]
        cls.source={'parts':[{'ids':part} for part in ids]}
        cls.rows={}
        cls.stream=[]
        for stage,part in enumerate(ids,1):
            for rank,i in enumerate(part):
                empty=i>=1947
                cls.rows[i]=dict(structure='Fixture.Wall_C',skin='None' if empty else '/DollhouseDeluxe/Blueprints/Wall',
                    skinId=0 if empty else 1375642,skinVariant=0 if empty else 48117,
                    skinData=dict(stringParams=[] if empty else ['VRT^59'],floatParams=[],nameParams=[],objectParams=[]))
                token='bare' if empty else '48117/VRT^59'
                cls.stream.append(dict(id=i,stage=stage,built=rank,run='source',path='recorded',
                    policy='build-copy',apply=1,menu=0,decision='no-menu',as_requested=1,structure='Wall_C',
                    predicted_before=token,predicted_final=token,target=token))

    def run_plan(self, at=0, changes=None, cut=False):
        f=StringIO()
        c=csv.DictWriter(f,list(self.stream[0]))
        c.writeheader()
        c.writerows([dict(row,**changes) if changes and i==at else row
                     for i,row in enumerate(self.stream[:-1] if cut else self.stream)])
        f.seek(0)
        with patch.object(cp.study,'original',return_value=self.rows):
            return cp.plan(self.source,f)

    def test_only_1947_actions(self):
        plan=self.run_plan()
        self.assertEqual(plan[1691],dict(stage=2,built=0,args=['VRT^59']))
        self.assertEqual(sum(bool(e['args']) for e in plan),1947)
        self.assertEqual(len(plan),2148)
        self.assertTrue(all(not v['args'] for v in plan[-201:]))

    def test_reject_out_of_order_or_unrelated_rows(self):
        for change in (dict(built=7),dict(stage=2),dict(id=0),dict(run='wheel'),
                       dict(policy='stock'),dict(structure='Door_C'),dict(decision='menu')):
            with self.subTest(change=change),self.assertRaises(ValueError):
                self.run_plan(1,change)
        with self.assertRaises(ValueError):
            self.run_plan(cut=True)

    def test_never_take_a_different_skin_from_csv(self):
        for i,value in ((0,'48117/VRT^58'),(0,'48115/VRT^59'),(0,'anything'),(1947,'48117/VRT^59')):
            with self.subTest(i=i,value=value),self.assertRaises(ValueError):
                self.run_plan(i,dict(predicted_before=value,predicted_final=value,target=value))
