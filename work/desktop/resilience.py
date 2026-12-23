"""Guard history retention and resource isolation, using a disposable copy only."""
from host_test import ROOT,app_path,editor,tempdir,wait_for,sync_playwright
from contextlib import closing
from pathlib import Path
import json, os, sqlite3, shutil, subprocess

def versions(pw,root):
    work=root/'workspace'
    with editor(pw,work,'--empty')as(_,p,issues):
        data=p.evaluate("""async()=>{
           const src=JSON.parse(localStorage.getItem('ark-architect:local:1'))
           const original=JSON.parse(src.templateText)
           const project=i=>JSON.stringify({...src,templateText:JSON.stringify({...original,name:'Retention test',description:'v'+i})})
           const put=(i,kind='draft')=>arkAssets.send('save',{kind,body:project(i)})
           const snap=await put(0,'snapshot')
           const imported=await put(1,'import')
           for(let i=2;i<42;i++)await put(i)
           const last=await put(41)
           const same=await put(41)
           const peek=async id=>arkAssets.send('read',{version:id})
           const current=await peek(0)
           const deny=async (name,params)=>{try{await arkAssets.send(name,params);return false}catch{return true}}
           return [last===same,current===project(41),await peek(snap)===project(0),await peek(imported)===project(1),
             await deny('read',{scope:'garden',version:snap}),await deny('read',{scope:'unknown',version:snap}),
             await deny('save',{body:'[]',kind:'draft'}),await deny('save',{body:project(44),kind:'invalid'})]
        }""")
        assert all(data)and not issues,(data,issues)
        p.set_viewport_size({'width':1024,'height':620})
        p.locator('#workspace').click()
        p.locator('#deskSummary .desk-rev').wait_for()
        assert p.evaluate("()=>document.getElementById('desk').scrollWidth<=document.getElementById('desk').clientWidth+1")
        assert p.locator('.desk-row').count()==27
        p.locator('#deskBackup').scroll_into_view_if_needed()
        p.locator('#deskClose').click()
    with closing(sqlite3.connect((work/'workspace.db').as_uri()+'?mode=ro',uri=True))as db:
        assert db.execute("PRAGMA integrity_check").fetchone()==('ok',)
        assert dict(db.execute("SELECT kind,count(*) FROM versions WHERE title='Retention test' GROUP BY kind"))=={'snapshot':1,'draft':24,'import':1}
    with editor(pw,work)as(_,p,issues):
        assert p.locator('#project').inner_text()=='Retention test' and not issues
        assert p.evaluate("()=>JSON.parse(JSON.parse(localStorage.getItem('ark-architect:local:1')).templateText).description==='v41'")
    print('Retention, duplicate writes, invalid documents, scope boundaries, stale cache, 1024px: OK')

def resources(pw,root):
    src=app_path().parent
    cfg=json.loads((src/'library.json').read_bytes())
    lib=(src/cfg['directory']).resolve()
    copy=root/'app'
    dest=root/'fake-library'
    copy.mkdir();dest.mkdir()
    exe=copy/app_path().name
    shutil.copyfile(app_path(),exe)
    shutil.copytree(src/'App',copy/'App')
    cfg['directory']='../fake-library'
    for k in ['catalog.db','resources.pack']:shutil.copyfile(lib/k,dest/k)
    (copy/'library.json').write_text(json.dumps(cfg))
    with closing(sqlite3.connect((dest/'catalog.db').as_uri()+'?mode=ro',uri=True))as db:
        key,at=db.execute("SELECT a.id,o.offset FROM assets a JOIN objects o ON a.sha=o.sha WHERE a.kind='wk-original' LIMIT 1").fetchone()
    with (dest/'resources.pack').open('r+b')as stream:
        stream.seek(at);bad=stream.read(1)[0]^1
        stream.seek(at);stream.write(bytes([bad]))
    with editor(pw,root/'read','--empty',exe=exe)as(_,p,_):
        assert p.evaluate("async()=> (await arkAssets.send('stats')).errors===0")
        result=p.evaluate("""async key=>{
          const reply=await fetch(arkAssets.url(key))
          return [reply.status,(await arkAssets.send('stats')).errors]
        }""",key)
        assert result==[404,1],result
        assert p.locator('#count').inner_text().startswith('0 件')
        assert p.evaluate("()=>!!arkAssets.json('core').catalog")
    # Deliberately invalid metadata must fail before opening the editor.
    cfg['indexSha256']='0'*64
    (copy/'library.json').write_text(json.dumps(cfg))
    test=root/'damaged'
    result=subprocess.run([exe,'--test-root',test,'--empty'],timeout=30,creationflags=subprocess.CREATE_NO_WINDOW)
    assert result.returncode!=0 and (test/'startup-error.txt').exists() and not (test/'ready.json').exists()
    assert not (test/'workspace.db').exists()
    print('Corrupt unused block did not affect startup. Access refused. Invalid index did not touch drafts: OK')

if __name__=='__main__':
    os.environ.setdefault('ARK_V2_EXE',str(ROOT/'outputs/ARK-Architect-V2/ARK Architect.exe'))
    with tempdir()as tmp,sync_playwright()as pw:
        versions(pw,Path(tmp))
        resources(pw,Path(tmp))
