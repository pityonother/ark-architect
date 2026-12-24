"""Compare native snapshots from identical hammer files at different PIE clock rates."""
from pathlib import Path
import argparse
import json
import math
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'work/devkit'))
from placement_log import check, digest, load, materialize, order_map
from verdict import rotation_error


def same_components(a,b):
    # Multiple door leaves can share the same mesh asset path.
    pool=list(b)
    for x in a:
        t=x['local']
        for idx,y in enumerate(pool):
            u=y['local']
            if (x['asset']==y['asset'] and math.dist(t[0],u[0])<=.1
                    and rotation_error(t[1],u[1]) <= .05 and math.dist(t[2],u[2]) <= .0001):
                pool.pop(idx)
                break
        else:
            return False
    return not pool


def compare(a,b):
    left,right=[load(d/'scene.json') for d in (a,b)]
    check(all(s['defaultCollision'] and not s['diagnostic'] and s['state']=='complete'
              for s in (left,right)) and left['engine']==right['engine'], '需要同版本、默认碰撞下的完整施工')
    old,new=[materialize(load(d/'snapshot-native.json'),'id') for d in (a,b)]
    check(old.keys()==new.keys() and len(old)==left['total']==right['total'],'实际构件编号不符')
    same={k:[] for k in ('metadata','geometry','visible')}
    for i,x in old.items():
        y=new[i]
        if any(x[k]!=y[k] for k in ('cl','skin','mod','cosmetic','kind','strings','floats','extras','colors')):
            same['metadata'].append(i)
        if 'objects' in x and 'objects' in y and x['objects']!=y['objects'] and i not in same['metadata']:
            same['metadata'].append(i)
        if math.dist(x['location'],y['location'])>.1 or rotation_error(x['rotation'],y['rotation'])>.05:
            same['geometry'].append(i)
        if not same_components(x['visible'],y['visible']):
            same['visible'].append(i)
    stages=[]
    for n,(s,t) in enumerate(zip(left['stages'],right['stages'],strict=True),1):
        old_hash=digest(a/f'{n:02}.template')
        check(old_hash and old_hash==digest(b/f'{n:02}.template') and s['ids']==t['ids'],'两份模板不相同')
        prev,_=order_map(s)
        now,_=order_map(t)
        rate=t['timing']
        check(len(now)==t['count'] and rate['observed']==rate['original'] and rate['priorClock']==1.
              and rate['rate']==8. and rate['restoredClock']==1. and s['interval']==t['interval']
              and s['batchSize']==t['batchSize'] and not s.get('changedOnUpload') and not t.get('changedOnUpload'),
              '引擎间隔、倍率还原或上传字段不符')
        known=len(prev)==s['count']
        detail=dict(stage=n,count=s['count'],sha256=old_hash,uploadSame=s['order']==t['order'],
                    builtSame=(prev==now if known else None),timing=rate,
                    buildSec=[s['elapsed'],t['elapsed']],presses=[s['fireCount'],t['fireCount']],
                    visits=sum(len(k['ids']) for k in t.get('skinChecks',[])))
        if known:
            detail['changedPositions']=sum(k!=v for k,v in zip(prev,now))
            detail['firstDifferences']=[[i,k,v] for i,(k,v) in enumerate(zip(prev,now)) if k!=v][:6]
        stages.append(detail)
    times=[s['stop']-s['start'] for s in (left,right)]
    return dict(original=a.name,accelerated=b.name,engine=right['engine'],total=len(old),stages=stages,
                differences=same,seconds=times,speedup=times[0]/times[1],
                allObjectsObserved=all('objects' in x for d in (old,new) for x in d.values()),
                scope='场景启动到该次施工结束。含等待及走位。未计编辑器启动和对照图。比较两份快照共同记录的参数、网格和姿态。')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('original',type=Path)
    parser.add_argument('accelerated',type=Path)
    arg=parser.parse_args()
    print(json.dumps(compare(arg.original,arg.accelerated),ensure_ascii=False,indent=2))
