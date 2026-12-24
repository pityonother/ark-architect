"""The journal may not turn a file index, a menu visit or a missing field into evidence."""
import csv
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

if __package__:
    from . import placement_log as p
    from .test_verification import entry, actor
else:
    import placement_log as p
    from test_verification import entry, actor


class Journal(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)
        a, b = entry(0), entry(20)
        b.update(skin='Mod.C', skinId=111, skinVariant=42,
                 skinData=dict(floatParams=[2.], stringParams=['VRT^59'], nameParams=['A'], objectParams=['obj']))
        rows = [a,b]
        ids = [45,11]
        self.job = dict(id='sample', parts=[dict(ids=ids, template=dict(entries=rows))])
        self.write('job.json', self.job)
        self.write('ordered-01.json',dict(entries=[b,a]))
        x,y = actor('Floor_5'), actor('Floor_20')
        for n,item in enumerate((x,y)):
            item.update(structureId=n+100,skinStrings=[],skinNames=[],skinFloats=[],skinObjects=[],
                        cosmeticId=0,cosmeticVariant=0,visibleMeshes=['/a/Floor.Floor'])
        y['location'][0]+=20
        self.write('actors-01.json',[x,y])
        self.after=deepcopy([x,y])
        self.after[1].update(skin='Mod.C', skinStrings=['VRT^59'],skinObjects=['obj'],skinFloats=[2.],
                             skinNames=['A'], cosmeticId=111,cosmeticVariant=42,
                             visible=[dict(asset='/a/Arch.Arch',local=[[0,0,0],[0,0,90],[1,1,1]],
                                           world=[[140,1,10],[0,0,90],[1,1,1]],materials=['M.Glass'])])
        self.write('final-01.json',self.after)
        self.stage=dict(name='=FORMULA', count=2, ids=ids, order=[1,0], origin=[120,1,0], rotation=[0,0,0],
                        method='menu', accepted=True, comparison={'pairs':[[11,'Floor_20'],[45,'Floor_5']]},
                        pressTimeline=[dict(at=0,skin=False,paint=True),dict(at=1,skin=False,paint=True)],
                        builtOrder=[45,11],builtIndices=[0,1],steps=[[.6,1,1],[3,2,1]],
                        orderEvents=[dict(count=1,ids=[45],at=.6),dict(count=2,ids=[11],at=3.0)],
                        skinChecks=[dict(ids=[45,11],visited=2,series=[42],at=6.0)])
        self.scene=dict(job='sample', diagnostic=False, start=0,stop=8, state='complete',
                        defaultCollision=True, engine='5.8.3',stages=[self.stage])
        self.write('scene.json',self.scene)
        self.log=self.dir/'placement-events.jsonl'
        self.log.write_text(''.join(p.pack(dict(stage=1,count=k+1,observed=.6+2.4*k,press=k+1,
                 entries=[dict(id=i,built=k,upload=1-k,file=k,actor=t)]))+'\n'
                 for k,(i,t) in enumerate([(45,x),(11,y)])),encoding='utf8')

    def write(self, file, obj):
        (self.dir/file).write_text(p.pack(obj),'utf8')

    def table(self):
        db=sqlite3.connect(p.publish(self.dir))
        self.addCleanup(db.close)
        return db

    def test_bad_optional_choices_do_not_hide_the_actual_run(self):
        from unittest.mock import patch
        self.job['dreamhouse'] = True
        self.write('job.json',self.job)
        real = p.load
        def load(path,default=None):
            if Path(path).name=='rose-choices.json':
                return dict(version='1375642_9404233',choices=[{}])
            return real(path,default)
        errors=[]
        with patch.object(p,'load',side_effect=load):
            path=p.publish(self.dir,errors)
        self.assertEqual(len(errors),1)
        self.assertIn('蓝图',errors[0])
        db=sqlite3.connect(path)
        self.addCleanup(db.close)
        self.assertEqual(db.execute('SELECT count(*),count(blueprint_idx) FROM placement').fetchone(),(2,0))
        delta=p.other_skin_parameters(path)
        self.assertEqual(delta['checked'],1)
        self.assertTrue(all(set(row['fields']) <= {'floatParams','nameParams','objectParams'} for row in delta['differences']))

    def test_menu_is_optional_and_not_counted_as_native(self):
        after = [dict(x, id=i) for i,x in zip([45,11],self.after)]
        native = deepcopy(after)
        native[1]['skinStrings']=[]
        self.write('snapshot-native.json',native)
        self.write('snapshot-menu.json',after)
        self.write('menu-menu.json',dict(state='complete'))
        db=self.table()
        self.assertEqual(db.execute('SELECT run,actual_vrt FROM placement WHERE id=11 ORDER BY run').fetchall(),
                         [('menu','VRT^59'), ('native',None)])
        self.assertEqual(db.execute('SELECT DISTINCT run FROM replay').fetchall(), [('native',)])
        db.close()
        self.write('menu-menu.json',dict(state='cancelled'))
        db=self.table()
        self.assertEqual(db.execute('SELECT run FROM run').fetchall(), [('native',)])
        db.close()
        self.write('menu-menu.json',dict(state='complete'))
        self.write('snapshot-menu.json',[after[1]])
        errors=[]
        db=sqlite3.connect(p.publish(self.dir,errors))
        self.addCleanup(db.close)
        self.assertEqual(db.execute('SELECT run FROM run').fetchall(), [('native',)])
        self.assertIn('仅包含原生建造', errors[0])

    def test_live_ready_before_first_piece(self):
        self.log.unlink()
        self.assertEqual(list(p.live(self.dir)), [])

    def test_blueprint_table_must_match_class_series_and_vrt(self):
        db=self.table()
        db.execute('UPDATE placement SET mod=1375642 WHERE id=11')
        spec=db.execute('SELECT spec FROM placement WHERE id=11').fetchone()[0]
        record=dict(skin='Mod.C',spec=spec,series=42,vrt='VRT^59',tag='Wall',size=71,
                    value=dict(index=58,variant=59,title='Example',components=['A']),neighbors=[])
        for case in (dict(spec='Other'),dict(skin='Other'),dict(series=45),{}):
            p.attach_variants(db, dict(version='1375642_9404233',choices=[dict(record,**case)]))
            val=db.execute('SELECT blueprint_idx,actual_vrt FROM placement WHERE id=11').fetchone()
            self.assertEqual(val,(None if case else 58,'VRT^59'))
        record['value']['index']=59
        with self.assertRaises(ValueError):
            p.attach_variants(db, dict(version='1375642_9404233',choices=[record]))

    def test_exact_indices_parameters_and_mesh(self):
        db=self.table()
        self.assertEqual(db.execute('SELECT file_idx,upload_idx,built_idx,seq,press,apply_skin,visit_idx,'
           'menu_sample,structure_id,link,spawn_vrt,before_vrt,actual_vrt,params_ok,exact,wx,rx,rot_error '
           'FROM placement WHERE id=11').fetchone(),
           (1,0,1,1,2,0,1,1,101,'BuiltStructures',None,None,'VRT^59',1,None,140,20,0))
        self.assertEqual(db.execute('SELECT model,materials FROM mesh WHERE id=11').fetchone(),
                         ('Arch','["M.Glass"]'))
        self.assertEqual(db.execute('SELECT COUNT(*) FROM replay').fetchone(),(2,))
        with (self.dir/'placements.csv').open(encoding='utf-8-sig',newline='') as f:
            self.assertEqual([int(r['id']) for r in csv.DictReader(f)],[45,11])
        self.assertEqual(p.safe_cell(' =SUM(1)'),"' =SUM(1)")
        self.assertEqual(p.safe_cell(-25),-25)

    def test_no_assumed_order_or_time(self):
        self.log.unlink()
        for name in ('builtOrder','orderEvents','pressTimeline','skinChecks'):
            del self.stage[name]
        self.write('scene.json',self.scene)
        db=self.table()
        self.assertEqual(db.execute('SELECT built_idx,seq,observed_sec,press,apply_skin,menu_sample,link '
            'FROM placement WHERE id=11').fetchone(),(None,None,None,None,None,None,'class+pose'))

    def test_observed_partial_batches_and_unplaced_actor(self):
        self.partial()
        db=self.table()
        self.assertEqual(db.execute('select status,actual_model,seq from placement where id=11').fetchone(),
                         ('未对位',None,None))
        self.assertFalse(db.execute('select * from replay').fetchall())

    def partial(self):
        with self.log.open('rb') as f:
            first=f.readline()
        self.log.write_bytes(first)
        self.scene['state']='partial'
        self.stage['orderEvents'].pop()
        self.stage['builtOrder'].pop()
        self.stage['skinChecks']=[]
        self.stage['comparison']['pairs']=[[45,'Floor_5']]
        self.write('scene.json',self.scene)
        self.write('final-01.json',self.after[:1])

    def test_stopped_while_missing_and_zero_reason_code(self):
        self.partial()
        self.stage['issues']=[dict(index=11,gameIndex=0,code=0,reason='放置条件未满足',snap=False,parent=None)]
        self.write('scene.json',self.scene)
        db=self.table()
        self.assertEqual(db.execute('select status,placement_code,failure_reason,snapped,actual_model,press,seq '
                                    'from placement where id=11').fetchone(),
                         ('未建成',0,'放置条件未满足',0,None,None,None))

    def test_conflicting_unplaced_index(self):
        self.partial()
        self.stage['issues']=[dict(index=11,gameIndex=1,code=0)]
        self.write('scene.json',self.scene)
        with self.assertRaisesRegex(ValueError,'关联错误'):
            p.publish(self.dir)

    def test_directly_identified_snap_offset_kept_for_diagnosis(self):
        self.after[1]['location'][0]+=.21
        self.write('final-01.json',self.after)
        db=self.table()
        label,error=db.execute('select status,pos_error from placement where id=11').fetchone()
        self.assertEqual(label,'建筑位姿有差异')
        self.assertAlmostEqual(error,.21)

    def test_unknown_event_not_invented(self):
        with self.log.open('ab') as f:
            f.write(b'{"partial":')
        self.assertEqual([r['id'] for r in p.live(self.dir)],[45,11])
        with self.assertRaises(ValueError):
            p.publish(self.dir)

    def test_newer_corruption_preserves_previous_index(self):
        path=p.publish(self.dir)
        prior=p.digest(path)
        self.after[1]['structureId']=5
        self.write('final-01.json',self.after)
        with self.assertRaisesRegex(ValueError,'实体 ID'):
            p.publish(self.dir)
        self.assertEqual(p.digest(path),prior)

    def test_menu_visits_are_not_success(self):
        self.after[1]['skinNames']=[]
        self.write('final-01.json',self.after)
        db=self.table()
        self.assertEqual(db.execute('select menu_sample,params_ok,status from placement where id=11').fetchone(),
                         (1,0,'皮肤参数有差异'))
        self.assertEqual(p.other_skin_parameters(self.dir/'placements.sqlite'),
                         dict(checked=1,differences=[dict(id=11,fields=['nameParams'])]))

    def test_mixed_or_duplicate_indices_refused(self):
        for indices in ([45,45],[0,1],[11,45],[45]):
            self.stage['builtOrder']=indices
            self.write('scene.json',self.scene)
            with self.assertRaises(ValueError):
                p.publish(self.dir)

    def test_stock_preserves_actual_prefix(self):
        s=dict(ids=[8,99,4],builtIndices=[0,1,2],
               stock=[dict(at=0,builtIds=[4,8]),dict(at=2,builtIds=[99])])
        self.assertEqual(p.order_map(s),([4,8,99],'stock.BuiltIndices'))
        s['stock'][1]['at']=1
        with self.assertRaises(ValueError):
            p.order_map(s)


if __name__=='__main__':
    unittest.main()
