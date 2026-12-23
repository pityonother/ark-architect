"""Create an offline sample index linked to unmodified, audited JSON files."""
from assets import *
import csv,gzip,zipfile
CATEGORIES={'base':'基地','utility':'实用设施','decorative':'装饰','trap':'陷阱','farm':'农场','turret-tower':'炮塔','pvp':'PvP 建筑','other':'其他','fob':'前哨站','arena':'竞技场','defense':'防御','industrial':'工业'}
LABELS={'vanilla':'原版可用','mod':'需要模组','unknown':'未标注'}
def simple(v):
    # Spreadsheet-visible strings must not be interpreted as formulas.
    if not isinstance(v,str):return v
    return "'"+v if v.lstrip().startswith(('=','+','-','@'))or v.startswith(('\r','\n','\t'))else v
def sheet(rows):
    out=io.StringIO(newline='')
    csv.writer(out).writerows([[simple(v) for v in row] for row in rows])
    return out.getvalue().encode('utf-8-sig')
def status(w):
    if not w['files']:return '原站未提供文件' if not w['sourceCount'] else '原站文件不可用'
    if w['failed']:return '部分文件不可用'
    return '可编辑'
def alias(v,key):
    return {'url':urljoin(HOST,key),'positions':[i+1 for i,s in enumerate(v['jsonFiles']) if s==key],
            'buildingIndexes':[b['index'] for b in v['buildings'] if b.get('downloadUrl')==key]}
def make(partial=False):
    data=load(CACHE/'browse.json');items=data['items']
    assert len(items)==data['total']==len(set(v['slug'] for v in items)) and not data['duplicates']
    audit=load(CACHE/'audit.json');result=audit['result']
    index=[];binaries={};pictures={};primary={};sources={};filemap={};issues=[];totals=collections.Counter()
    for v in items:
        slug=v['slug']
        orig=links(v)
        images=coverkey(v)
        w=dict(id=slug,title=v['title'],category=v['category'],by=v['username'],date=v['createdAt'][:10],downloads=v['downloads']or 0,
            likes=v['likes']or 0,mode=v['pvpType'],label={'Vanilla':'vanilla','Needs mods':'mod'}.get(v['modsLabel'],'unknown'),
            mods=[[p['name'],bool(p.get('required',p.get('is_required')))] for p in v['mods']],sourceCount=len(orig),listed=v['structureCount'],
            files=[],failed=0,photo='',original='',similar='')
        if images:
            w['original']=urljoin(HOST,images)
            img=file('covers',images)
            if img.is_file():
                buf=img.read_bytes();q=sig(buf)
                thumb=CACHE/'thumbs'/(q+'.webp')
                if thumb.is_file():img=thumb;buf=img.read_bytes();q=sig(buf)
                elif len(buf)>=97000 and not partial:raise ValueError('Run node wikily/thumbs.mjs')
                if q not in pictures:
                    with Image.open(io.BytesIO(buf)) as im:
                        pictures[q]={'path':img.relative_to(CACHE).as_posix(),'type':Image.MIME[im.format]}
                w['photo']=q
            elif not partial:issues.append([slug,'cover',images])
        unique_in_work={}
        for s in orig:
            full=url(s)
            entry=alias(v,s)
            f=file('originals',s)
            sha=sig(f.read_bytes())if f.is_file() else ''
            row=result.get(sha)
            if not row or row.get('error') or row.get('empty'):
                w['failed']+=1
                issues.append([slug,'unavailable' if not f.is_file() else 'invalid',full])
                filemap[(slug,s)]=['','',entry,'未取得有效原件']
                continue
            sources[full]=sha
            if sha not in binaries:
                thumb=CACHE/'models'/(sha+'.jpg')
                pictured=thumb.is_file()and thumb.with_suffix('.json').is_file()
                if pictured:
                    rid=load(thumb.with_suffix('.json'))
                    assert rid['sha']==sha and rid['pieces']==row['n'] and rid['image']==sig(thumb.read_bytes())
                if not partial:
                    assert pictured,('No 3D view',slug,sha)
                    assert sig(gzip.decompress((CACHE/'gzip'/(sha+'.gz')).read_bytes()))==sha
                binaries[sha]={'path':f.relative_to(CACHE).as_posix(),'model':pictured}
                totals['structures']+=row['n'];totals['bytes']+=row['length'];totals['matched']+=row['hit']
            if sha not in unique_in_work:
                idx=len(w['files'])+1
                record={k:row[k]for k in ('name','creator','n','types','hit','skins','matched')}
                record.update(hash=sha,model=binaries[sha]['model'],materials=[x[0]for x in row['materials']],aliases=0,indices=[],order=idx)
                w['files'].append(record);unique_in_work[sha]=record
                primary[(slug,sha)]=f
            part=unique_in_work[sha]
            part['aliases']+=1
            part['indices'].extend(entry['buildingIndexes'])
            filemap[(slug,s)]=[part['order'],sha,entry,'已下载']
        w['n']=sum(p['n']for p in w['files'])
        totals['links']+=len(orig)
        totals['works']+=bool(w['files']);totals['multi']+=len(w['files'])>1;totals['parts']+=len(w['files'])
        totals['photos']+=bool(w['photo'])
        if w['files'] and w['photo']:totals['compare']+=1
        index.append(w)
    totals.update({'distinct':len(binaries),'urls':len(sources),'total':len(index),'pages':data['pages'],'pve':sum(x['mode']=='pve' for x in index),
        'requests':len(set(url(k) for v in items for k in links(v))),'models':sum(1 for r in binaries.values()if r['model'])})
    for w in index:
        if not w['files']:
            related=next((a for a in index if a['id']!=w['id'] and a['title']==w['title'] and a['by']==w['by'] and a['files'] and a['n']==w['listed']),None)
            if related:w['similar']=related['id']
    meta={'date':data['start'][:10],'categories':CATEGORIES,'labels':LABELS,'totals':dict(totals),'items':index}
    put(CACHE/'issues.json',issues);put(CACHE/'library.json',meta);put(CACHE/'resources.json',{'binaries':binaries,'pictures':pictures})
    log('Totals',dict(totals),'issues',len(issues))
    if not partial:
        assert len(binaries)==totals['models'] and not audit['bad']
        assert all(problem[1]=='unavailable' and problem[0]=='2642' for problem in issues),issues[:2]
        assert totals['works']==len(index)-sum(1 for w in index if not w['sourceCount'])-len(issues)
        archive(items,meta,filemap,primary)
    return meta
def pathfor(slug,i):return f'Templates/{slug}/Wikily-{slug}-{int(i):02}.json'
def archive(items,meta,filemap,primary):
    index=meta['items'];total=meta['totals'];raw=CACHE/'Wikily-Templates.zip'
    table=[['作品编号','作品名','发布者','模式','分类','模组标签','模组名称','编辑状态','不同文件数','各文件构件数之和','站点标注构件数','作者配图','首次发布日','下载量','喜欢','来源','同作者同名另作']]
    parts=[['作品编号','作品名','发布者','库内文件','原始模板名称','模板内创作者','构件','匹配基础模型','皮肤件','匹配皮肤','SHA-256','Wikily 建筑索引（从 0 开始）','列表文件位置（从 1 开始）','来源状态','原件链接','作品页']]
    expected={}
    for orig,w in zip(items,index):
        slug=w['id'];site=BROWSE+'/'+slug
        table.append([slug,w['title'],w['by'],w['mode'].upper(),CATEGORIES[w['category']],LABELS[w['label']],
            ' / '.join(m[0]+('（必需）'if m[1] else '（可选）') for m in w['mods']),status(w),len(w['files']),w['n'] if w['files'] else '',
            w['listed'],'有' if w['photo']else '无',w['date'],w['downloads'],w['likes'],site,w['similar']])
        for s in links(orig):
            order,sha,entry,state=filemap[(slug,s)]
            out=pathfor(slug,order) if order else ''
            if out:expected[out]=(sha,primary[(slug,sha)])
            p=w['files'][order-1] if order else {}
            parts.append([slug,w['title'],w['by'],out,*[p.get(x,'') for x in ('name','creator','n','hit','skins','matched')],sha,
                ' / '.join(map(str,entry['buildingIndexes'])),' / '.join(map(str,entry['positions'])),state,entry['url'],site])
    save(CACHE/'Wikily-Index.csv',sheet(table))
    save(CACHE/'Wikily-Files.csv',sheet(parts))
    assert len(expected)==total['parts']
    readme=f"""方舟建筑工坊 · Wikily 原始模板库　{meta['date']} UTC

共 {total['total']:,} 个公开作品，可打开 {total['works']:,} 个。每件作品单独建目录，共 {total['parts']:,} 个 JSON。
不同作品可能共用同一个文件。按原始字节去重后有 {total['distinct']:,} 份独立内容。
打开 Wikily-Index.csv 查作品，Wikily-Files.csv 查各源链接、站点编号与 SHA-256。
文件名的末尾编号为库内顺序，从 01 开始。站点建筑索引、数组位置可能不同，详见文件对照表。
同一作品内，文件字节完全相同的多个链接指向同一个原件。不同内容均保留。
目录注明了未提供文件或失效的条目。没有用其他作品替换缺失文件。

使用时可以将单份 JSON 拖入 ARK-Architect.html，或者直接从工坊「示例库」选取。
多文件可能是不同版本或需手动对位，逐份检查后再叠加。清单中的构件数为各文件之和。
模组需求以作品页和服务器环境为准。离线读写与预览已核对，尚未在游戏中验证。
作品与图片归原作者所有。此备份用于本机检查，请保留出处，尊重原作者的使用条件。
"""
    with zipfile.ZipFile(raw.with_suffix('.partial'),'w',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        z.writestr('使用说明.txt',readme.encode('utf-8-sig'))
        for n in ('Wikily-Index.csv','Wikily-Files.csv'):z.write(CACHE/n,n)
        for name,(h,f) in expected.items():z.write(f,name)
    with zipfile.ZipFile(raw.with_suffix('.partial'))as z:
        assert len(z.namelist())==len(expected)+3
        for name,(h,f)in expected.items():assert sig(z.read(name))==h
        for n in ('Wikily-Index.csv','Wikily-Files.csv'):assert z.read(n)==(CACHE/n).read_bytes()
    raw.with_suffix('.partial').replace(raw)
    log('Verified ZIP hashes',len(expected),'files',raw.stat().st_size,'bytes')
if __name__=='__main__':make('--partial' in sys.argv)

