"""Per-work review sheet for failed links and missing local base meshes."""
from buildlib import *
def review():
    lib=load(CACHE/'library.json')
    data=load(CACHE/'audit.json')['result']
    rows=[];counts=collections.Counter()
    for w in lib['items']:
        miss=collections.Counter()
        incomplete=[]
        for f in w['files']:
            diff=f['n']-f['hit']
            detail=data[f['hash']]['missing']
            assert sum(detail.values())==diff
            miss.update(detail)
            if diff:incomplete.append(f"{f['order']:02}（{diff:,} 件）")
        missing=sum(miss.values())
        if not missing and w['files']:continue
        work=w['n'];matched=work-missing
        if not w['files']:
            rank=0;state=status(w)
        elif not matched:
            rank=1;state='仅占位模型'
        else:
            rank=2;state='部分占位模型'
        counts[state]+=1
        official=sum(n for k,n in miss.items() if k.startswith('/Game/'))
        desc=[]
        for k,n in miss.most_common():
            mount=k.strip('/').split('/')[0]
            short=k.split('.')[-1]
            desc.append(f'{mount}/{short} × {n}')
        note=' / '.join(desc)
        if w['similar']:note='另见同一作者的同名作品 #'+w['similar']+'。内容是否相同未确认。'
        line=['#'+w['id'],state,w['title'],w['by'],w['mode'].upper(),LABELS[w['label']],work or '',
            matched if work else '',missing if work else '',official if work else '',missing-official if work else '',
            len(miss) if work else '',' / '.join(incomplete),note,BROWSE+'/'+w['id']]
        assert len(note)<30000 and len(line)==15
        rows.append((rank,matched/max(work,1),-missing,int(w['id']),line))
    table=[['示例库搜索词','核查项','作品名','发布者','模式','原站模组标签','构件总数（各文件合计）','匹配基础模型','占位件数','占位中 /Game/ 路径','占位中其他路径','未匹配种类数','涉及文件（库内编号及占位件数）','未匹配构件类型与数量（资源根目录 / 类名）或补充说明','Wikily 原作']]
    table.extend(r[-1] for r in sorted(rows))
    raw=sheet(table)
    seen=list(csv.reader(io.StringIO(raw.decode('utf-8-sig'))))
    assert len(seen)==len(table)and len({row[0]for row in seen})==len(table)
    for row in seen[1:]:
        assert len(row)==15
        if row[6]:assert int(row[6])==int(row[7])+int(row[8]) and int(row[8])==int(row[9])+int(row[10])
    dest=ROOT.parent/'outputs'/'Wikily-Check.csv'
    save(dest,raw)
    assert sig(dest.read_bytes())==sig(raw)
    log('Review rows',len(rows),dict(counts))
if __name__=='__main__':review()

