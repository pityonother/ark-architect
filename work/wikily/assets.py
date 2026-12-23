"""Download the files exposed on catalog cards. Never POST or increment counters."""
from sync import *
import io
from PIL import Image
def url(key):
    if key.startswith('/api/media/'):return MEDIA+key[len('/api/media/'):]
    return urljoin(HOST,key)
def cover(key,w=384):
    if key.startswith("/api/media/") and "/owner/" in key:return urljoin(HOST,key)+"?w="+str(w)
    u=url(key)
    if not u.startswith(MEDIA):raise ValueError('Unexpected cover origin')
    return 'https://img.wikily.gg/unsafe/w:'+str(w)+'/'+base64.urlsafe_b64encode(u.encode()).decode().rstrip('=')
def unique(x):return list(dict.fromkeys(x))
def links(v):
    return unique(v['jsonFiles']+[k['downloadUrl'] for k in v['buildings'] if k.get('downloadUrl')])
def coverkey(v):
    return v['coverUrl'] or next(iter(v['images']),'')
def file(kind,key):
    return CACHE/kind/(sig(url(key).encode())+('.json' if kind=='originals' else '.img'))
def validate(kind,buf):
    if kind=='originals':
        if buf.lstrip(b'\xef\xbb\xbf \r\n\t\x00')[:1] not in (b'{',b'['):raise ValueError('Unexpected template content, '+str(buf[:32]))
    else:
        with Image.open(io.BytesIO(buf)) as im:
            if im.format not in {'JPEG','PNG','WEBP','AVIF','GIF'} or not min(im.size)>0:raise ValueError('Unexpected image')
            im.verify()
def get(kind,key,seq):
    target=file(kind,key)
    if target.is_file():return 'cached',target.stat().st_size
    if kind=='originals':
        u=url(key) if seq%2==0 else urljoin(HOST,key)
        hdr='application/json,*/*'
    else:
        u=cover(key,384 if seq%2==0 else 640) if seq<3 else urljoin(HOST,key)
        hdr='image/avif,image/webp,image/*,*/*'
    raw,source,ct=fetch(u,.215 if seq==0 else .55,32<<20,hdr)
    validate(kind,raw)
    save(target,raw)
    return 'saved',len(raw)
def collect(kind,items):
    keys={}
    for v in items:
        refs=links(v) if kind=='originals' else [coverkey(v)]
        for k in refs:
            if not k:continue
            keys.setdefault(url(k),k)
    pending=list(keys.values())
    total=len(pending)
    log(kind,total,'distinct URLs')
    for i in range(4):
        n=0;sz=0;errors={}
        with cf.ThreadPoolExecutor(max_workers=5 if not i else 2) as tasks:
            work={tasks.submit(get,kind,k,i):k for k in pending}
            for future in cf.as_completed(work):
                key=work[future];n+=1
                try:result,b=future.result();sz+=b
                except Exception as e:
                    errors[key]=str(e)[:240]
                    if len(errors)<=12:log(kind,'error',sig(key.encode())[:10],str(e)[:110])
                if n%100==0 or n==len(pending):log(kind,'pass',i+1,n,'/',len(pending),'errors',len(errors),'MB',round(sz/1e6,1))
        pending=list(errors)
        put(CACHE/(kind+'-errors.json'),errors)
        if not pending:break
        if i<3:time.sleep(3*(i+1))
    log(kind,total-len(pending),'of',total,'verified downloads. Missing',len(pending))
if __name__=='__main__':
    data=load(CACHE/'browse.json')['items']
    if '--owners' in sys.argv:
        data=[v for v in data if '/owner/' in coverkey(v)]
        sys.argv.remove('--owners')
    for arg in sys.argv[1:]or ['originals','covers']:
        assert arg in ('originals','covers')
        collect(arg,data)

