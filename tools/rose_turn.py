"""Pack only the independently verified alternate drafts. Source templates stay intact."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/'tools'))
from work.devkit import rose_research as rr, rose_study, report
from rose_stages import site_guide,create_zip
from rose_map import data,export,aligned_steps

HOME=ROOT/'outputs/方舟工坊实测/绯蔷宫双锤研究'

def check(condition,message):
    if not condition:
        raise ValueError(message)


def cap_geometry(asset):
    import numpy as np
    import base64
    from placement_view import Models
    limits,n,data,indices,groups=Models().geometry(asset)
    xyz=np.frombuffer(base64.b64decode(data),'<u2').reshape(n,3)/65535.
    lo,hi=np.reshape(limits,(2,3))
    xyz=lo+xyz*(hi-lo)
    triangles=np.frombuffer(base64.b64decode(indices), '<u2' if n<65536 else '<u4').reshape(-1,3)
    turned=xyz*[-1,-1,1]
    points=xyz[triangles].mean(axis=1)
    a,b,c=(turned[triangles[:,j]] for j in range(3))
    norm=np.cross(b-a,c-a)
    area=np.linalg.norm(norm,axis=1)*.5
    norm/=np.maximum(2*area[:,None],1e-10)
    # Distance to a triangle is the normal offset above its interior, otherwise
    # the nearest edge segment. Compare the same metric at each face centroid.
    def distances(sample):
        p=sample[:,None,:]
        inside=np.broadcast_to(area>1e-8,(len(p),len(area))).copy()
        best=np.full_like(inside,np.inf,dtype=float)
        for x,y in ((a,b),(b,c),(c,a)):
            d=y-x
            delta=p-x
            inside&=np.einsum('ijk,jk->ij',delta,np.cross(norm,d))>=-1e-9
            along=np.einsum('ijk,jk->ij',delta,d)/np.maximum((d*d).sum(axis=1),1e-12)
            r=delta-d*np.clip(along,0,1)[:,:,None]
            best=np.minimum(best,np.einsum('ijk,ijk->ij',r,r))
        sq=np.where(inside,np.einsum('ijk,jk->ij',p-a,norm)**2,best)
        return np.sqrt(sq.min(axis=1))
    gaps=np.concatenate([distances(points[i:i+64]) for i in range(0,len(points),64)])
    order=np.argsort(gaps)
    quantiles=np.cumsum(area[order])/area.sum()
    return dict(model=asset,faces=len(points),sizeCm=(hi-lo).round(4).tolist(),maxSampleCm=float(gaps.max()),
                medianSampleCm=float(gaps[order[np.searchsorted(quantiles,.5)]]),
                p95SampleCm=float(gaps[order[np.searchsorted(quantiles,.95)]]),
                areaMeanSampleCm=float(np.average(gaps,weights=area)),
                note='按本机工坊网格各三角形的面心到转向后最近三角面的距离统计。按面积加权，未比较纹理和光照。')


def supplies(scene,steps,folder,split):
    catalog=rr.read(ROOT/'work/output/desktop/projects/index.json')['rose']['materials']
    order=[r['item'] for r in catalog]
    cols=[]
    for r in catalog:
        row=[]
        for stage in scene['stages']:
            t=stage['materials'].get(r['item'])
            if t:
                check(t['required']==t['before']-t['after'],'实际用料不匹配')
            row.append(t['required'] if t else 0)
        check(sum(row)==r['total'],'工程用料不符')
        cols.append(dict(item=r['item'],name=r['name'],total=r['total'],per=row))
    check([sum(row['per'][i] for row in cols) for i in range(len(steps))]==
          [s['count'] for s in steps],'实际用料漏项')
    if split:
        parts=[(j,b) for j,s in enumerate(scene['stages'],1) for b in s['stock']]
        labels=[f"{k:02}{chr(65+n)} {'开' if b['skin'] else '关'}" for k,s in enumerate(scene['stages'],1)
                for n,b in enumerate(s['stock'])]
        with (folder/'逐批备料.csv').open('w',encoding='utf-8-sig',newline='') as f:
            out=csv.writer(f)
            out.writerow(['成品 / 施工套皮肤']+labels+['全楼','物品类名'])
            for i,k in enumerate(order):
                counts=[b['supplies'].get(k,0) for _,b in parts]
                check(sum(counts)==cols[i]['total'],'各批用料不符')
                out.writerow([cols[i]['name'],*counts,sum(counts),k])
            out.writerow(['本批数量',*[len(b['builtIds']) for _,b in parts],2148])
            out.writerow(['本锤累计',*[len(b['builtIds'])+b['at'] for _,b in parts]])
    return cols


def verify_resave(folder,body):
    results=rr.read(folder/'readback-native.json')['items']
    check(len(results)==len(body)==2148,'现场记录缺行')
    for a in body:
        row=results[str(a['id'])]
        value=row['resaved']
        check(row['actor'].split('.')[-1]==a['name'] and
              (value['s'] or 'None',value['mod'],value['family'],value['params'])==
              (a['skin'],a['mod'],a['cosmetic'],a['strings']),'保存函数取样不一致')


def package(folder, preview, destination=HOME):
    parent=Path(destination)
    job=rr.read(folder/'job.json')
    original=rose_study.pristine(rose_study.DEFAULT_PAIR)
    total=len(job['parts'])
    pair=total==2
    expected=rr.turned_pair(original,job['id']) if pair else rr.turned_four(original,job['id'])
    expected['labSpeed']='quick'
    check(job==expected and report.validate(job)==2148, '不符合本次两个独立试验之一')
    stats=rr.evaluate(original,folder,'native',rr.read(preview),rr.read(ROOT/'work/output/skins/index/all-shapes.json'))
    scene=rr.read(folder/'scene.json')
    summary=stats['summary']
    measured=summary['revision']['result']
    target=rr.design_rows(original,job)
    actual=rr.read(folder/'snapshot-native.json')
    verify_resave(folder,actual)
    check(report.summarize(scene)['verified'] and not summary['dyeDifferences'] and not summary['alteredBare']
          and all(s['timing']['priorClock']==s['timing']['restoredClock']==1 for s in scene['stages'])
          and all(not s.get('copyEvents') for s in scene['stages']), '需默认碰撞、无补选的完工记录')
    wanted=1522 if pair else 1947
    check(measured['all']['exact']==measured['all']['metadata']==wanted
          and summary['all']['exact']==wanted-8 and measured['all']['appearance']==1947
          and measured['boxes']['exact']==(0 if pair else 293)
          and all(row['exact'] for row in summary['revision']['caps']), '关键评分或半柱未通过')
    reviewed=[x for x in stats['items'] if x['id'] in rr.CAPS]
    check(all(r['metadata'] and r['mesh'] and not r['pose'] for r in reviewed),'修订项的原稿差异不符')
    sources={s['visible'][0]['asset'] for s in actual if s['id'] in rr.CAPS}
    check(len(sources)==1,'檐柱模型不统一')
    gap=cap_geometry(next(iter(sources)))
    caption='八柱转向两锤' if pair else '八柱转向四锤'
    index='08' if pair else '07'
    target_dir=parent/(index+'－'+caption)
    archive=parent/('绯蔷宫－'+caption+'.zip')
    target_dir.mkdir(exist_ok=True,parents=True)
    labels=['石构与步道','外墙与庭院'] if pair else ['石构与步道','三层窗墙','玻璃屋顶与灯饰','玫瑰花廊']
    names=['RoseTurn2-01-Frame.template','RoseTurn2-02-Facade.template'] if pair else [
       'RoseTurn4-01-Frame.template','RoseTurn4-02-Windows.template','RoseTurn4-03-Glass.template','RoseTurn4-04-Garden.template']
    hint=[
       '平地起步。正门面向花廊。检查两侧花园步道是否完整，沿主楼中线保留两格缺口。',
       '移到主楼背面，面向后门。实测站位相对首锤原点 X +50.20 米、Y −2.48 米，向下看 4.5°。确认 #366 首面窗墙吸在地基边缘，避开向外一格的步道。',
       '留在背面中门外，抬头检查 #603 温室墙与顶层石墙的接缝，再核对三处屋顶高度。',
       '回到花廊右侧，站在 #2053 铺石上，略向下看。预览中的 #2066 要落在两格缺口内。']
    if pair:
        hint=[hint[0],hint[-1]+' 请按逐批备料表操作施工套皮肤开关。']
    job.setdefault('anchors',[0,8])
    # The regular placement sheet reports against the original palace. This
    # map represents the alternate draft and must use its verified target yaw.
    body=data(original,job,stats)
    for p in body['points']:
        if p[0] in rr.CAPS:
            check(p[7]==3 and p[5]==180,'檐柱计分意外')
            p[5]=target[p[0]]['rot']['yaw']
            p[7]=1
    body['summary']=dict(summary,**measured)
    steps=aligned_steps(job,scene,body,hint,labels,names)
    for record,step in zip(summary['steps'],steps,strict=True):
        check(record['error']==0,'吸附偏移不为零')
        step['error']=record['error']
    for j,s in enumerate(steps,1):
        check(s['sha256']==hashlib.sha256((folder/f'{j:02}.template').read_bytes()).hexdigest(),'模板变化')
        shutil.copyfile(folder/f'{j:02}.template',target_dir/s['file'])
    tables=supplies(scene,steps,target_dir,pair)
    membership={i:k for k,s in enumerate(job['parts'],1)for i in s['ids']}
    site_guide(target_dir,target,steps,membership,tables)
    position=target_dir/(('两' if pair else '四')+'锤对位图.html')
    text=position.read_text('utf8').replace('<span>绯蔷宫</span>','<span>绯蔷宫 · 八柱转向</span>')
    if pair:
        text=text.replace('每锤选择<strong>全部自动建造</strong>，保留染色，<strong>关闭建造时套用皮肤</strong>。放置前检查方向和接缝。',
                          '保留<strong>自动建造、染色、仅模板等级</strong>。第一锤关施工套皮肤，第二锤按<strong>关 → 关 → 开 → 关</strong>分批供料。')
        check('关 → 关 → 开 → 关' in text,'两锤开关说明缺失')
    position.write_text(text,'utf8')
    groups=export(body,target_dir,caption+' · 与转向稿核对')
    check(groups['parts']==1947-wanted,'缺少变体数不符')
    if pair:
        counts=[[len(t['builtIds']) for t in s['stock']] for s in scene['stages']]
        check(counts==[[1073],[52,448,574,1]],'分批件数与说明不同')
        process="""全程使用 Template Tier Only（仅模板等级）、自动建造和染色。备料按逐批备料.csv 进行。避免附近库存提前供应其他材料。施工套皮肤开关默认键位为长按 E，材料档位默认为长按 Q，请按实际键位与界面状态确认。
第一锤 1,073 件，关闭施工套皮肤，完工点应用皮肤，只选模板皮肤，再完成。
第二锤 1,075 件，一次落锤，分四批补料。待每批缺料停下后继续同一锤。
  02A  关　52 件。8 面温室墙、36 片温室斜屋顶和 8 件温室斜墙。
  02B  关　448 面石墙。累计 500 件，另留一面墙到最后。
  02C  开　574 件。按表补齐其余物品，暂时别给最后那面墙。累计 1,074 件。
  02D  关　最后 1 面石墙。满 1,075 件时点应用皮肤，只选模板皮肤，再完成。
此版本只能自动还原基础与外墙两系列的变体。花园 380 件，家具与灯具 45 件，合计 425 件仍为默认变体，包括 293 个小装饰箱。看花廊效果请用完整四锤或原稿五锤。
"""
    else:
        process="""每锤开启全自动建造和染色，材料档位选 Template Tier Only（仅模板等级），关闭建造时套用皮肤。
每次建完都点 应用皮肤 → 只选模板皮肤 → 完成。等上一把锤结束再对位下一把。不要直接点完成。
第一锤 1,073 件，石构和步道。第二锤 449 面窗墙。第三锤 246 件玻璃、金属屋顶及灯饰。第四锤 380 件花廊与庭园。
本次四次完工均只使用原版菜单，没有逐件补选。293 个小装饰箱全部匹配。
"""
    instructions=f"""绯蔷宫 · {caption}

这是独立的转向稿。2,148 件的位置、建材、染色、目标皮肤与变体均不变。只把八根半柱的偏航角从 180° 变成 0°，改接下方的整柱。金属装饰的朝向会改变。要保留原稿每处朝向，请使用五锤或九锤。

从空地开始，只用这一套文件。按文件编号施工，不要与其他方案混用。需要已安装并能使用的 Deluxe Dreamhouse 1375642，实测版本 9404233。无需另装辅助模组。先看{position.name}和逐锤备料.csv。偏移已经写入模板，不要再手动叠加。实际落点不对时取消预览，重新对位。

{process}
站位与落点
"""+'\n'.join(f"{j:02}  {s['file']}  {s['hint']}" for j,s in enumerate(steps,1))+f"""

本机 ARK DevKit 5.8.3，TestMapArea 独立世界，默认碰撞。按转向稿核对，{wanted:,} / 1,947 件匹配系列、变体、网格和组件姿态。按未改动原稿的姿态核对，{wanted-8:,} / 1,947 件完全吻合。201 件无皮肤构件全部保持原状。游戏内保存函数再次取样，2,148 件的皮肤类、模组、系列和字符串参数与现场一致。
构件对位图和构件位置.csv 按转向稿统计。转向编号为 #1516 至 #1519、#1631 至 #1634。控制开关、移动和分批供料都需要实际操作。正式客户端、联网与重登未验证。
"""
    (target_dir/'先读我.txt').write_text(instructions,'utf-8-sig')
    report.dump(target_dir/'施工核验.json',dict(original=rr.rose.STOCK,revision=rr.TURNED,ids=sorted(rr.CAPS),
              originalScore=summary['all'],draftScore=measured,readback=len(actual),geometry=gap,
              seconds=summary['elapsed'],steps=steps,engine=scene['engine'],groups=groups))
    report.dump(target_dir/'对位信息.json',dict(design=rr.TURNED,steps=steps,materials=tables,
              ids=[p['ids'] for p in job['parts']],units='cm'))
    chosen=['先读我.txt',position.name,'构件对位图.html','构件位置.csv','逐锤备料.csv','对位信息.json','施工核验.json']
    if pair:
        chosen.append('逐批备料.csv')
    chosen+=names
    (target_dir/'SHA256.txt').write_text(''.join(hashlib.sha256((target_dir/k).read_bytes()).hexdigest()+'  '+k+'\n'
                                      for k in chosen),'utf8')
    return archive,create_zip(archive,target_dir,chosen+['SHA256.txt'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('preview',type=Path)
    parser.add_argument('--destination',type=Path,default=HOME)
    args=parser.parse_args()
    print(*package(args.folder,args.preview,args.destination))
