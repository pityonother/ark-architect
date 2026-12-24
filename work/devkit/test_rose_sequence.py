"""Offline contracts for the measured completion-menu path. No game data needed."""
from copy import deepcopy
from pathlib import Path
import json
import unittest

if __package__:
    from . import rose_sequence as rose
else:
    import rose_sequence as rose


def fixture():
    """Public field shapes, no reference game data. Check classification and errors."""
    row = dict(skin='S', skinId=1, skinVariant=2, skinData=dict(stringParams=['VRT^4']),
               structure='/Example/DecorBox/B.B_C')
    template = dict(entries=[row]*2147+[dict(row,skin='None')])
    job = dict(id='new',parts=[dict(template=template,ids=list(range(2148)))])
    actor = dict(cl=row['structure'], applied=True, skin='S', mod=1, cosmetic=2, strings=['VRT^4'],
                 floats=[],extras=[],visible=[dict(asset='/mock/frame.frame')])
    actors = [dict(actor,id=i) for i in range(2148)]
    actors[-1].update(skin='None',applied=False,mod=0,cosmetic=0,strings=[])
    stage = dict(accepted=True,selected=True,flags=dict(build=True,apply=False,paint=True,resolve=False),
                 nativeRoundtrip=True,changedOnUpload=[],snapped=True,displacement=0)
    scene = dict(job='new',stages=[deepcopy(stage) for _ in rose.STEPS])
    model = rose.mesh_digest(['/mock/frame'])
    reference = dict(source=rose.STOCK,models={str(i):model for i in range(2147)})
    return job,scene,actors,reference


class SequenceTests(unittest.TestCase):
    def test_only_exact_known_project_and_verified_pack(self):
        for extra in (dict(),dict(ledge=True),dict(dreamhouse=False)):
            request=dict(parts=[],fingerprint=rose.STOCK,dreamhouse=True)
            request.update(extra)
            with self.assertRaises(ValueError):
                rose.prepare(request)

    def test_signature_not_sensitive_to_key_order_or_integral_float(self):
        self.assertEqual(rose.signature([dict(z=20.0,x=78.3)]),rose.signature([dict(x=78.3,z=20)]))
        self.assertNotEqual(rose.signature([dict(z=20)]),rose.signature([dict(z=20.01)]))

    def test_elevated_template_is_reversible(self):
        data=dict(loc=dict(x=3900.,y=0,z=2000),skinData=dict(stringParams=['VRT^2']))
        before=deepcopy(data)
        pivot=(3900,0,1800)
        local=rose.translated(data,pivot)
        self.assertEqual(local['loc'],dict(x=0,y=0,z=200))
        self.assertEqual(rose.translated(local,pivot,1),before)
        local['skinData']['stringParams'].clear()
        self.assertEqual(data,before)

    def test_mesh_multiplicity_and_case(self):
        self.assertEqual(rose.mesh_digest(['a','b']),rose.mesh_digest(['b','a']))
        self.assertNotEqual(rose.mesh_digest(['a','a']),rose.mesh_digest(['a']))

    def test_variant_number_alone_does_not_count(self):
        job,scene,actors,ref=fixture()
        actors[3]['cosmetic']=9
        actors[4]['strings']=[]
        actors[5]['visible']=[]
        actors[6]['applied']=False
        actors[-1]['skin']='extra'
        report=rose.judge(job,scene,actors,ref)
        self.assertEqual([3,4,6],report['parameterDifferences'])
        self.assertEqual([5],report['meshDifferences'])
        self.assertEqual([2147],report['changedBare'])
        self.assertEqual(2143,report['decorMatches'])
        self.assertEqual(8,report['joins'])

    def test_block_wrong_method_or_incomplete_world(self):
        for change in (dict(accepted=False),dict(snapped=False),dict(displacement=10),
                       dict(changedOnUpload=[3]),dict(flags=dict(build=True,apply=True,paint=True,resolve=False)),
                       dict(flags=dict(build=True,apply=False,paint=True,resolve=True))):
            job,scene,actors,ref=fixture()
            scene['stages'][3].update(change)
            with self.assertRaises(ValueError):
                rose.judge(job,scene,actors,ref)
        job,scene,actors,ref=fixture()
        actors[-1]=actors[0]
        with self.assertRaises(ValueError):
            rose.judge(job,scene,actors,ref)

    def test_bare_actors_cannot_keep_stale_cosmetics(self):
        job,scene,actors,ref=fixture()
        self.assertEqual([],rose.judge(job,scene,actors,ref)['changedBare'])
        actors[-1]['cosmetic']=48119
        self.assertEqual([2147],rose.judge(job,scene,actors,ref)['changedBare'])

    def test_actual_local_templates_when_installed(self):
        library=Path(__file__).parents[1]/'output/desktop/projects'
        if not (library/'01-base.json').is_file():
            self.skipTest('Local examples not installed')
        parts=[]
        cursor=0
        for name in ('01-base.json','02-part.json'):
            t=json.loads((library/name).read_text('utf-8-sig'))
            n=len(t['entries'])
            parts.append(dict(template=t,ids=list(range(cursor,cursor+n))))
            cursor+=n
        request=dict(id='stock',parts=parts,fingerprint=rose.STOCK,dreamhouse=True)
        source=deepcopy(request)
        result=rose.prepare(request)
        self.assertEqual(request,source)
        items={i:e for p in request['parts'] for i,e in zip(p['ids'],p['template']['entries'])}
        restored={}
        for p,(_,anchor,delta,_) in zip(result['parts'],rose.STEPS,strict=True):
            self.assertEqual(p['ids'][0],anchor)
            self.assertEqual(p['template']['snapOverrides'],[0])
            for i,e in zip(p['ids'],p['template']['entries'],strict=True):
                self.assertNotIn(i,restored)
                restored[i]=rose.translated(e,delta,1)
        self.assertEqual(items,restored)
        short=rose.prepare(dict(request,roseCompact=True,roseSequence=True,labSpeed='quick'))
        self.assertEqual([len(q['ids']) for q in short['parts']],[782,449,246,291,380])
        self.assertEqual(short['labSpeed'],'quick')
        for p,(_,anchor,delta,_) in zip(short['parts'],rose.steps_for(short),strict=True):
            self.assertEqual(p['ids'][0],anchor)
            self.assertEqual(p['template']['snapOverrides'],[0])
            self.assertEqual(len({r['skinVariant'] for r in p['template']['entries']}-{0}),1)
            for i,e in zip(p['ids'],p['template']['entries'],strict=True):
                self.assertEqual(items[i],rose.translated(e,delta,1))
        self.assertEqual(request,source)
        with self.assertRaises(ValueError):
            rose.prepare(dict(request,labSpeed='faster'))
        request['parts'][0]['template']['entries'][0]['loc']['x']+=1
        with self.assertRaises(ValueError):
            rose.prepare(request)
