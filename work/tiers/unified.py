"""Independently compare the full library with the untouched Wikily archive.
The standardized templates are stored separately, one folder per author work.
"""
from pathlib import Path
import csv,collections,hashlib,io,gzip,json,zipfile
here=Path(__file__).resolve().parent
work=here.parent
out=work.parent/'outputs'
cache=work/'wikily/cache'
read=lambda f:json.loads(f.read_bytes())
index=read(here/'eligible.json')
catalog=read(work/'snap/catalog.json')['classes']
sig=lambda b:hashlib.sha256(b).hexdigest()
def check(f):
 h=f['hash']
 src=gzip.decompress((cache/'gzip'/(h+'.gz')).read_bytes())
 dst=(cache/'unified'/(h+'.json')).read_bytes()
 assert sig(src)==h and sig(dst)==f['digest']
 x=json.loads(src);y=json.loads(dst)
 a,b=x.pop('entries'),y.pop('entries')
 assert x==y and len(a)==len(b)==f['n']
 assert f['green']+f['count']+f['other']==len(a)
 changed=protected=0
 for i,(e,d) in enumerate(zip(a,b)):
  p,q=e.pop('structure'),d.pop('structure')
  old,new=catalog.get(p,{}),catalog.get(q,{})
  if old.get('material')=='温室' or 'greenhouse' in p.lower():
   assert p==q and e==d,(h,i);protected+=1
   continue
  if p!=q:
   changed+=1
   assert old.get('tag')==new['tag'] and new['material']==f['level']
   assert new['material']!='温室' and 'greenhouse' not in q.lower()
   assert p.startswith('/Game/') and q.startswith('/Game/')
   assert not (d.get('bIsFlipped') and old.get('flippable') and new.get('flippable')==False)
  for k,expected in dict(skin='None',skinId=0,skinVariant=0,skinData=dict(floatParams=[],nameParams=[],stringParams=[],objectParams=[])).items():
   e.pop(k,None);assert d.pop(k)==expected
  assert e==d,(h,i)
 assert (protected,changed)==(f['green'],f['from']),(h,protected,changed)
 return dst
def csvtext(v):return "'"+v if str(v).lstrip().startswith(('=','+','-','@'))else v
def run():
 hashes={};names={};levels=collections.Counter()
 rows=[['作品编号','作品名','作者','分件','模板名','原可换材质','统一后等级','总件数','可换件','实际替换','已同级','温室保留','其他保留','未匹配','恢复基础外观','文件','原始 SHA-256','统一后 SHA-256']]
 meta=read(cache/'library.json')['totals']
 dst=out/'Wikily-Unified.zip'
 temp=dst.with_suffix('.partial')
 with zipfile.ZipFile(temp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=4) as z:
  for w in index['items']:
   for f in w['files']:
    h=f['hash']
    if h not in hashes:
     data=check(f)
     hashes[h]=sig(data)
     if len(f['sources'])>1:levels[f['level']]+=1
     if len(hashes)%500==0:print('Validated',len(hashes),flush=True)
    else:data=(cache/'unified'/(h+'.json')).read_bytes()
    name='Templates/'+w['id']+'/'+str(f['order']).zfill(2)+'-'+h[:10]+'.json'
    assert name not in names and hashes[h]==sig(data)
    z.writestr(name,data);names[name]=hashes[h]
    rows.append([w['id'],csvtext(w['title']),csvtext(w['by']),f['order'],csvtext(f['name']),' / '.join(m+' '+str(n) for m,n in f['sources']),f['level'] or '无可换件',f['n'],f['count'],f['from'],f['count']-f['from']-f['left'],f['green'],f['other'],f['left'],f['skins']-f['protectedSkins'],name,h,hashes[h]])
  assert len(hashes)==meta['distinct'] and len(names)==meta['parts'] and len(index['items'])==meta['works']
  content=io.StringIO(newline='')
  csv.writer(content).writerows(rows)
  (out/'Wikily-Unified.csv').write_text(content.getvalue(),encoding='utf-8-sig',newline='')
  z.write(out/'Wikily-Unified.csv','Wikily-Unified.csv')
  z.writestr('使用说明.txt',('方舟建筑工坊 · 基础建筑模板库\r\n\r\n'
    '按作品编号打开 Templates 下的文件夹。分件编号对应示例库的第几份。解压后将单份 JSON 拖进工坊查看。\r\n'
    '混合材质优先选择覆盖可换件最多的等级，同等覆盖优先使用原搭配中已有的较高等级。\r\n'
    '温室逐字段原样保留。其他构件使用基础建筑，保留染色、朝向、坐标、翻面、变体和对位点。设施、未核实的特殊件和模组件保留原类型。\r\n'
    '作者原件另存于 Wikily-Templates.zip。超过 2,000 件时建议在工坊内分段。换材后请复核支撑和碰撞，未在游戏内测试。\r\n').encode('utf-8-sig'))
 with zipfile.ZipFile(temp) as z:
  assert len(z.namelist())==len(names)+2
  for n,h in names.items():assert sig(z.read(n))==h,n
  assert z.read('Wikily-Unified.csv')==(out/'Wikily-Unified.csv').read_bytes()
 temp.replace(dst)
 print('Verified',len(hashes),'distinct files and',len(names),'downloads. Mixed',levels)
if __name__=='__main__':run()
