"""Small offline contracts. These tests need no editor and start no game."""
from copy import deepcopy
import unittest

if __package__:
    from .worker import engine_activity
    from .report import validate, summarize
    from .verdict import match_upload, compare, rotation_error
else:
    from worker import engine_activity
    from report import validate, summarize
    from verdict import match_upload, compare, rotation_error


def entry(x=0):
    return dict(structure='/Game/House/Floor.Floor_C',loc=dict(x=x,y=0,z=10),
                rot=dict(pitch=0,roll=0,yaw=0),bIsFlipped=False,variant='None',skin='None',
                skinData={},skinId=0,skinVariant=0,colors=[14,5,0,1,0,0])


def actor(name='Floor_C_0'):
    return dict(name=name,cl=entry()['structure'],location=[120,1,10],rotation=[0,0,0],
                flip=False,skin='None',variant='None',colors=entry()['colors'])


class TestVerification(unittest.TestCase):
    def test_fresh_memory_report_only(self):
        head=b'LogD3D12RHI: Warning: Video memory usage is overbudget by '
        self.assertIn('2398 MB',engine_activity(head+b'111 MB\n'+head+b'2398 MB (using 6000 MB)'))
        self.assertIn('显存',engine_activity(b'LogStreaming: XYZ\n'+head+b'500 MB'))
        self.assertEqual(engine_activity(head+b'0 MB'),'')
        self.assertEqual(engine_activity(b'LogGameAnalytics: Display: activity'),'')
        self.assertIn('模型',engine_activity(b'LogStaticMesh: processing'))

    def test_rotation(self):
        self.assertLess(rotation_error([0,90,0],[36,90,36]),.001)
        self.assertAlmostEqual(rotation_error([0,0,-179],[0,0,179]),2)
        self.assertAlmostEqual(rotation_error([0,0,0],[0,0,180]),180)

    def test_game_order(self):
        rows=[entry(1),entry(2),entry(2)]
        rows[1]['skinId']=18
        received=deepcopy([rows[2],rows[1],rows[0]])
        received[0]['colors']=[]
        self.assertEqual(match_upload(rows,received),([2,1,0],[2]))
        received[0]['bIsFlipped']=True
        with self.assertRaises(ValueError):
            match_upload(rows,received)

    def test_no_double_count(self):
        c=compare([entry(),entry()],[120,1,0],[actor()],[2014,11])
        self.assertEqual((c['matched'],c['missing']),(1,[11]))
        self.assertEqual(c['observedPaint'],1)

    def test_appearance_and_position_are_separate(self):
        a=actor()
        a.update(skin='Foo',colors=[],variant='M',flip=True)
        c=compare([entry()],[120,1,0],[a],[91])
        self.assertEqual(c['matched'],1)
        for k in ('skin','paint','variant','flip'):
            self.assertEqual(c[k+'Differences'],[91])
        a.update(location=[120.2,1,10])
        c=compare([entry()],[120,1,0],[a],[91])
        self.assertEqual((c['matched'],c['missing'],c['unexpected']),(0,[91],[a['name']]))

    def test_cosmetic_registration_does_not_prove_variant(self):
        e=entry()
        e.update(skin='Garden_C',skinId=40,skinVariant=48,skinData={'stringParams':['VRT^42']})
        a=actor()
        a.update(skin=e['skin'],cosmeticId=40,cosmeticVariant=48)
        def probe():
            return compare([e],[120,1,0],[a],[561])
        self.assertEqual(probe()['observedSkinVariants'],0)  # old report
        a.update(skinStrings=[])
        c=probe()
        self.assertEqual((c['matched'],c['skinDifferences'],c['cosmeticDifferences']),(1,[],[]))
        self.assertEqual((c['observedSkinVariants'],c['skinVariantDifferences']),(1,[561]))
        a.update(skinStrings=['VRT^42','SCALE^2'])
        self.assertEqual(probe()['skinVariantDifferences'],[])
        a.update(cosmeticVariant=49)
        self.assertEqual(probe()['cosmeticDifferences'],[561])
        self.assertEqual(probe()['skinVariantDifferences'],[561])
        # A same-pose pair must not be counted in observation order.
        other=deepcopy(e)
        other.update(skinVariant=49)
        b=deepcopy(a)
        b.update(name='Floor_C_1',cosmeticVariant=48)
        c=compare([e,other],[120,1,0],[a,b],[561,562])
        self.assertEqual(c['observedCosmetics'],2)
        self.assertEqual(c['skinVariantDifferences'],[])
        self.assertEqual(c['pairs'][0][1],b['name'])

    def test_stage_indices_and_native_inputs(self):
        p=dict(template=dict(dataVersion=1,entries=[entry()],snapOverrides=[0]),ids=[2014])
        req=dict(id='test',parts=[p])
        self.assertEqual(validate(req),1)
        req['parts'].append(deepcopy(p))
        with self.assertRaises(ValueError):
            validate(req)
        req['parts'][1]['ids']=[5]
        self.assertEqual(validate(req),2)
        for k,v in [('structure','C:/game'),('skin','Foo'),('bIsFlipped','0'),('skinId',False),
                    ('loc',dict(x=float('nan'),y=0,z=0))]:
            bad=deepcopy(req)
            bad['parts'][0]['template']['entries'][0][k]=v
            with self.assertRaises(ValueError):
                validate(bad)

    def test_diagnostics_never_grant_a_pass(self):
        c=compare([entry()],[120,1,0],[actor()],[37])
        s=dict(count=1,comparison=c,autoObserved=True,fireCount=1,ids=[37],
               confirmed=True,nativeRoundtrip=True,remainingAfterComplete=1)
        scene=dict(stages=[s],state='complete',total=1,stageCount=1,defaultCollision=True,diagnostic=False)
        self.assertTrue(summarize(scene)['verified'])
        for retained in [None,0,2]:
            changed=dict(scene,stages=[dict(s,remainingAfterComplete=retained)])
            self.assertFalse(summarize(changed)['verified'])
        two=dict(scene,total=2,stageCount=2,stages=[s,dict(s,remainingAfterComplete=2)])
        self.assertTrue(summarize(two)['verified'])
        self.assertFalse(summarize(dict(two,stages=[s,s]))['verified'])
        for k,v in [('stageCount',2),('total',2),('diagnostic',True),('defaultCollision',False),('state','partial')]:
            self.assertFalse(summarize(dict(scene,**{k:v}))['verified'])


if __name__=='__main__':
    unittest.main()
