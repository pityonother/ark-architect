"""Offline regression tests. No game, mod or proprietary geometry required."""
import unittest
from unittest.mock import patch
from pathlib import Path
import hashlib
import tempfile

if __package__:
    from .dreamhouse import DIGESTS, PACK, compare_runs, prepare
    from .visual_compare import compare_parts, transform
else:
    from dreamhouse import DIGESTS, PACK, compare_runs, prepare
    from visual_compare import compare_parts, transform


class TestCosmeticTrial(unittest.TestCase):
    def test_mount_is_restricted_to_the_verified_three_local_containers(self):
        with tempfile.TemporaryDirectory() as base:
            src=Path(base)/'source'
            src.mkdir()
            known={}
            for ext in ('pak','ucas','utoc'):
                data=('fixture-'+ext).encode()
                (src/(PACK+'.'+ext)).write_bytes(data)
                known[ext]=hashlib.sha256(data).hexdigest()
            (src/'misc.pak').write_bytes(b'unrelated')
            with patch.dict(DIGESTS,known,clear=True):
                dst=Path(base)/'test'
                dst.mkdir()
                flags=prepare(dst,src)
                self.assertIn('-pakdir="'+dst.as_posix()+'"',flags)
                self.assertEqual({p.name for p in dst.iterdir()},{PACK+'.'+ext for ext in known})
                self.assertTrue((src/'misc.pak').is_file())
                other=Path(base)/'other'
                other.mkdir()
                (other/'unexpected.pak').touch()
                with self.assertRaises(RuntimeError):
                    prepare(other,src)

    def test_a_mod_filename_does_not_authorize_unknown_content(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            (Path(a)/(PACK+'.pak')).write_bytes(b'synthetic')
            with self.assertRaises(RuntimeError):
                prepare(Path(b), Path(a))

    def test_preserve_first_pass_and_count_parameters_separately(self):
        box='/Game/Test/DecorBox/Small.Small_C'
        row=dict(structure=box,skinId=1375642,skinVariant=48119,skin='Garden',
                 skinData={'stringParams':['VRT^42']})
        job={'parts':[dict(ids=[81], template=dict(entries=[row]))]}
        first=dict(id=81,cl=box,name='Test_0',skin=row['skin'],mod=row['skinId'],
                   cosmetic=48119,strings=[],visible=[{'asset':'default'}])
        data_only=dict(first,strings=['VRT^42'])
        r=compare_runs(job,[first],[data_only])
        self.assertEqual((r['requested'],r['boxNative'],r['boxMenu'],r['changedModels']),(1,0,1,0))
        switched=dict(data_only,visible=[{'asset':'target'}])
        self.assertEqual(compare_runs(job,[first],[switched])['changedModels'],1)
        with self.assertRaises(ValueError):
            compare_runs(job,[first],[dict(switched,name='Other')])
        with self.assertRaises(ValueError):
            compare_runs(job,[first],[switched,switched])
        with self.assertRaises(ValueError):
            compare_runs(job,[first],[])
        for bad in (dict(switched,mod=0),dict(switched,cosmetic=48121),dict(switched,skin='Wrong')):
            self.assertEqual(compare_runs(job,[first],[bad])['menu'],0)

    def test_ue_angles_and_pairing_repeated_components(self):
        a=transform([0,0,0],[0,90,0],[1,1,1])
        b=transform([0,0,310],[0,0,90],[1,1,1])
        self.assertAlmostEqual(a[2,0],1.)
        self.assertAlmostEqual(b[1,0],1.)
        box=[-5,-5,0,5,5,10]
        parts=[('X',a,box),('X',b,box)]
        self.assertEqual(compare_parts(parts,[('X',b),('X',a)])['corner'],0.)
        self.assertIsNone(compare_parts(parts,[('X',b)]))
        self.assertIsNone(compare_parts(parts,[('X',a),('Y',b)]))

    def test_scale_mismatch_is_not_pivot_motion(self):
        box=[0,0,0,20,10,200]
        a=transform([0,0,0],[0,0,0],[1,1,1])
        b=transform([0,0,0],[0,0,0],[1,1,1.025])
        result=compare_parts([('A',a,box)],[('A',b)])
        self.assertAlmostEqual(result['corner'],5.)
        self.assertEqual(result['pivot'],0.)
        self.assertAlmostEqual(result['scale'],.025)


if __name__=='__main__':
    unittest.main()
