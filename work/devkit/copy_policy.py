"""Compile the standalone policy's result into a bounded disposable PIE test.

This module never installs a plugin. Use an independently verified, unchanged
two-file Rose Palace, with a named C++ output from --run source --policy build-copy.
Nothing is loaded from a retail process, and no runtime code is taken from CSV.
"""
from pathlib import Path
import argparse
import csv
import json
import re

if __package__:
    from . import rose_study as rs
    from . import rose_research as study
    from .placement_log import event_map
else:
    import rose_study as rs
    import rose_research as study
    from placement_log import event_map


def plan(source, stream):
    rows = study.original(source)
    index = {i: k for k,p in enumerate(source['parts'],1) for i in p['ids']}
    routes, expected = {}, [0,0,0]
    for line in csv.DictReader(stream):
        i, k, b = (int(line[n]) for n in ('id','stage','built'))
        if (i in routes or index.get(i) != k or expected[k] != b
                or [line[t] for t in ('run','path','policy','apply','menu','decision','as_requested')] !=
                    ['source','recorded','build-copy','1','0','no-menu','1']):
            raise ValueError('这不是原稿双锤的逐件施工复制试验')
        e = rows[i]
        value = line['predicted_before']
        if e['skin'] == 'None':
            if value != 'bare' or e['skinId'] or e['skinVariant']:
                raise ValueError('不允许给原始无皮肤件增加外观')
            command = []
        else:
            code = re.fullmatch(r'(48115|48117|48119|48121)/(VRT\^[1-9][0-9]?)',value)
            if (not code or int(code[1]) != e['skinVariant'] or e['skinId'] != 1375642 or
                    not e['skin'].startswith('/DollhouseDeluxe/Blueprints/') or
                    e['skinData']['stringParams'] != [code[2]] or
                    any(e['skinData'][f+'Params'] for f in ('float','object','name'))):
                raise ValueError(f'C++ 参数与原稿不一致 #{i}')
            command = [code[2]]
        if (line['predicted_final'] != value or line['structure'] != e['structure'].split('.')[-1] or
                line['target'] != value):
            raise ValueError('施工和完工预测不一致')
        routes[i] = dict(stage=k, built=b, args=command)
        expected[k] += 1
    if routes.keys()!=rows.keys() or sum(bool(r['args']) for r in routes.values())!=1947:
        raise ValueError('C++ 预测缺行')
    return [routes[i] for i in range(len(routes))]


def prepare(source, job_id, file):
    with file.open(encoding='utf-8-sig', newline='') as stream:
        routes = plan(source,stream)
    job = study.source_pair(source, job_id)
    job.update(experiment='build-copy',labSpeed='quick',cppDigest=study.rose.signature(routes))
    if rs.validate(job)!=2148 or study.rose.signature(job['parts']) != study.rose.STOCK:
        raise ValueError('原稿已变化')
    return job,routes


def launch(job):
    code = rs.editor_start(job)
    source = """probe={}
exec(compile((module/'cosmetic_trial.py').read_text('utf8'),'cosmetic_trial.py','exec'),probe)
ns['SkinProbe']=probe['Trial']
exec(compile((module/'copy_policy_pie.py').read_text('utf8'),'copy_policy_pie.py','exec'),ns)
"""
    return code.split('RESULT=')[0]+source+f"RESULT=ns['launch_copy'](ops,folder,{study.rose.signature(job)!r})\n"


def audit(folder):
    job=study.read(folder/'job.json')
    scene=study.read(folder/'scene.json')
    if (job.get('experiment')!='build-copy' or scene.get('skinExperiment')!='build-copy' or
            scene['state']!='complete' or not scene['defaultCollision'] or scene['diagnostic'] or
            study.rose.signature(job['parts'])!=study.rose.STOCK):
        raise ValueError('仅检查已完成的独立复制分支试验')
    recorded=event_map(folder)
    ground=study.original(job)
    finished={a['id']:a for a in study.read(folder/'snapshot-cpp.json')}
    actions,observed,skips=[],set(),0
    copied=set()
    for stage,record in enumerate(scene['stages'],1):
        if record['method']!='build' or record.get('accepted') or record['timing']['restoredClock']!=1:
            raise ValueError('施工路径不同或场景未恢复')
        for i,event in recorded[stage].items():
            a=event['actor']
            if (not a or i in observed or a['name']!=finished[i]['name'] or a['skin']!=ground[i]['skin']
                    or a['cl']!=ground[i]['structure']):
                raise ValueError('实体对应关系不符')
            observed.add(i)
        for x in record['copyEvents']:
            i=x['id']
            a=recorded[stage][i]['actor']
            b=finished[i]
            e=ground[i]
            if (i in copied or e['skin']=='None' or a['structureId']!=x['structureId'] or
                    e['skinData']['stringParams']!=x['applied'] or b['strings']!=x['applied'] or
                    a['skinStrings']!=x['prior'] or b['skin']!=e['skin'] or b['cosmetic']!=e['skinVariant']
                    or b['mod']!=e['skinId']):
                raise ValueError(f'现场参数或实体不符 #{i}')
            actions.append(x)
            copied.add(i)
            skips+=int(not x['sent'])
    if observed!=set(ground) or copied!={i for i,e in ground.items() if e['skin']!='None'}:
        raise ValueError('施工实录缺行')
    return dict(label='编辑器辅助实验', count=len(observed), planned=len(copied), sent=len(copied)-skips,
                skipped=skips, untouched=len(observed-copied),
                changedRanks=sum(x['planned']!=x['built'] for x in actions), actions=actions)


class Experiment(rs.StudyWorker):
    """Opt-in only. The normal worker and all game templates stay unchanged."""
    def run(self):
        import time
        self.status('launch','独立编辑器实验，按 C++ 预测应用变体')
        if self.send(launch(self.job))['pid']!=self.proc.pid:
            raise RuntimeError('会话不匹配')
        start=time.monotonic()
        while not self.scene.is_file():
            self.check()
            if time.monotonic()-start>2400:
                self.cancel.touch()
                raise TimeoutError('辅助试验超时')
            time.sleep(.8)
        s=study.read(self.scene)
        if s['state']!='complete':
            raise RuntimeError(s['detail'])
        study.check_build(self.source,self.job,s)
        self.send(rs.observe_editor().replace("snapshot('native')","snapshot('cpp')"))
        rs.dump(self.folder/'cpp-audit.json',audit(self.folder))
        self.summary=dict(state='complete', detail='独立实验完成，不计入纯模板结果')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--run',action='store_true')
    args=parser.parse_args()
    src=rs.pristine(rs.DEFAULT_PAIR)
    dest=args.output.resolve() if args.output else None
    job,routes=prepare(src, dest.name if dest else 'dry-run',args.csv)
    print('Validated',len(routes),'placements,',sum(bool(x['args']) for x in routes),'payloads')
    if not args.run:
        return 0
    if not dest or dest.exists():
        parser.error('需要新的独立目录')
    dest.mkdir(parents=True)
    rs.dump(dest/'source-job.json',src)
    rs.dump(dest/'job.json',job)
    rs.dump(dest/'cpp-plan.json',routes)
    return Experiment(dest,src,job,False).execute()


if __name__=='__main__':
    raise SystemExit(main())
