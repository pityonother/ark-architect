"""Import only public ASA Template Hammer catalog listings and linked media.
Downloads are idempotent. The page cache and source records stay separate from
the app. No login, interaction counters, uploads, or guessed IDs are needed.
"""
from __future__ import annotations
import base64,collections,concurrent.futures as cf,hashlib,json,math,os,re,sys,threading,time
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit,urljoin,unquote
import requests
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
CACHE=HERE/'cache'
PAGES=CACHE/'pages'
HOST='https://wikily.gg'
INDEX='/ark-survival-ascended/building-templates/templates'
BROWSE=HOST+'/zh-cn'+INDEX
MEDIA='https://media.wikily.gg/'
for f in [CACHE,PAGES]:f.mkdir(parents=True,exist_ok=True)
def now():return datetime.now(timezone.utc).isoformat(timespec='seconds')
def sig(x):return hashlib.sha256(x).hexdigest()
def save(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(path.name+'.partial')
    tmp.write_bytes(raw)
    tmp.replace(path)
def put(path,data):
    save(path,json.dumps(data,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf8'))
def log(*v):print(now(),*v,flush=True)
def load(path):return json.loads(path.read_bytes())
class Retry(Exception):pass
workers=threading.local()
lock=threading.Lock()
next_fetch=0
def fetch(url,delay=.25,maximum=10<<20,accept='*/*'):
    global next_fetch
    if not hasattr(workers,'client'):
        workers.client=requests.Session()
        workers.client.headers.update({'User-Agent':'ARK-Architect/1.0 (user-requested local template library)'})
    # A single limiter shared across download workers. Honor server backoff.
    for redirect in range(5):
        u=urlsplit(url)
        if u.scheme!='https' or u.hostname not in {'wikily.gg','media.wikily.gg','img.wikily.gg','r2.wikily.gg','building-templates-r2.wikily.gg'} or u.username or u.password or u.port:
            raise ValueError('Unrecognized public resource origin')
        if u.hostname=='wikily.gg' and not (u.path.startswith('/api/media/') or re.fullmatch(r'/api/ark/community/media/[\da-f-]{36}/building/\d+/[\da-f-]{36}\.json',u.path) or u.path.endswith(INDEX) or INDEX+'/' in u.path):
            raise ValueError('Only template listing and media paths are read')
        with lock:
            time.sleep(max(0,next_fetch-time.monotonic()))
            next_fetch=time.monotonic()+delay
        with workers.client.get(url,headers={'Accept':accept},timeout=(12,42),stream=True,allow_redirects=False) as r:
            if r.is_redirect:
                url=urljoin(url,r.headers['Location']);continue
            if r.status_code in (429,503):
                try:n=max(7,int(r.headers.get('Retry-After','15')))
                except ValueError:n=15
                with lock:next_fetch=max(next_fetch,time.monotonic()+n)
                raise Retry('Server backoff '+str(r.status_code))
            if r.status_code!=200:raise Retry('HTTP '+str(r.status_code))
            data=bytearray()
            for block in r.iter_content(65536):
                data.extend(block)
                if len(data)>maximum:raise ValueError('Size limit exceeded')
            return bytes(data),r.url,r.headers.get('Content-Type','')
    raise ValueError('Too many redirects')
def flight(raw):
    chunks=[]
    for m in re.finditer(r'self\.__next_f\.push\((\[1,"(?:[^"\\]|\\.)*"\])\)',raw):
        chunks.append(json.loads(m[1])[1])
    return ''.join(chunks)
def read_page(data,n):
    s=flight(data.decode('utf8'))
    decode=json.JSONDecoder().raw_decode
    if n==1:
        r=s.rfind('"rows":[')
        if r<0:raise ValueError('No first-page rows')
        rows,end=decode(s,r+7)
        total=int(re.match(r',"totalCount":(\d+)',s[end:])[1])
    else:
        k=s.rfind('"initialBrowse":')
        if k<0:raise ValueError('No paging state')
        state=decode(s,k+16)[0]
        if state['page']!=n or state['query'] or state['filters'] or state['facetValue'] or not state['complete']:raise ValueError('Unverified catalog state '+str(n))
        rows=state['rows'];total=int(state['total'])
    if not rows:raise ValueError('Empty listing page '+str(n))
    values=[]
    for row in rows:
        item=row['data']
        assert str(item['slug']).isdigit() and item['canonicalPath']=='building-templates/templates/'+str(item['slug'])
        if item.get('publicListing') is False:raise ValueError('Nonpublic entry in catalog')
        # Keep the author, listing data and original media references, not tracking fields.
        keys='slug title category username downloads likes createdAt isPvp pvpType verifiedCreator mods modsLabel cardTags buildingCount structureCount buildings jsonFiles images coverUrl publicListing'
        value={k:item.get(k) for k in keys.split()}
        for k in ['title','category','username']:
            if isinstance(value[k],str) and value[k].startswith('$$'):value[k]=value[k][1:]
        for b in value['buildings']:
            if isinstance(b,dict):b.pop('description',None)
        values.append(value)
    return {'page':n,'total':total,'rows':values,'sha256':sig(data)}
def page(n,refresh=False):
    dest=PAGES/(str(n)+'.json')
    if dest.is_file()and not refresh:return load(dest)
    suffix='?page='+str(n) if n>1 else ''
    cached={1:'directory.html',2:'page2.html'}.get(n,'missing')
    for i in range(4):
        url=[BROWSE,HOST+INDEX][i%2]+suffix
        try:
            local=CACHE/cached
            if i==0 and local.is_file() and not refresh:data=local.read_bytes()
            else:data=fetch(url,.65,accept='text/html')[0]
            row=read_page(data,n)
            row.update(source=url,at=now())
            put(dest,row)
            return row
        except Exception as e:
            log('page',n,'try',i+1,str(e)[:128])
            if i>=3:raise
            time.sleep(2**i)
def catalog(refresh=False):
    head=page(1,refresh)
    size=len(head['rows']);last=math.ceil(head['total']/size)
    allpages={1:head}
    log('Listing reports',head['total'],'items on',last,'pages')
    with cf.ThreadPoolExecutor(max_workers=3) as tasks:
        picks={tasks.submit(page,n,refresh):n for n in range(2,last+1)}
        for p in cf.as_completed(picks):
            allpages[picks[p]]=p.result()
            if len(allpages)%10==0 or len(allpages)==last:log('pages',len(allpages),'/',last)
    items={}
    duplicate=[]
    for n in sorted(allpages):
        for v in allpages[n]['rows']:
            key=int(v['slug'])
            if key in items:duplicate.append(key)
            items[key]=v
    totals=collections.Counter(r['total']for r in allpages.values())
    log('Distinct listings',len(items),'totals',totals,'duplicates',duplicate[:20])
    put(CACHE/'browse.json',{'start':head['at'],'pages':last,'total':head['total'],'items':list(items.values()),'counts':dict(totals),'duplicates':duplicate})
    if totals.keys()!={len(items)} or duplicate:log('NOTICE reconcile snapshot before publishing')
    return list(items.values())

if __name__=='__main__' and sys.argv[1:2]==['catalog']:catalog('--refresh' in sys.argv)

