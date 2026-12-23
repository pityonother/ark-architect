"""Isolated WebView2 harness for this project's own WPF process. No installed browser profile."""
from pathlib import Path
import time, os, subprocess, sys, json, tempfile, socket, contextlib, urllib.request, uuid
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'work/output/desktop'
DEFAULT=OUT/'candidate'/'ARK Architect.exe'
def app_path():
    return Path(os.environ.get('ARK_V2_EXE',DEFAULT)).resolve()
def tempdir():
    return tempfile.TemporaryDirectory(prefix='ark-editor-',ignore_cleanup_errors=True)
def wait_for(action,timeout=30):
    stop=time.monotonic()+timeout
    while time.monotonic()<stop:
        result=action()
        if result:return result
        time.sleep(.07)
    raise TimeoutError('Desktop test condition did not become true')

@contextlib.contextmanager
def editor(pw,root,*args,debug=True,exe=None,dialogs=True):
    root=Path(root).resolve()
    root.mkdir(parents=True,exist_ok=True)
    env=os.environ.copy()
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    flags=['--test-port',str(port)] if debug else []
    proc=subprocess.Popen([exe or app_path(),'--test-root',root,*flags,*args],env=env,creationflags=subprocess.CREATE_NO_WINDOW)
    browser=None;page=None;issues=[]
    try:
        def started():
            err=root/'startup-error.txt'
            if err.exists():raise AssertionError(err.read_text('utf-8'))
            if proc.poll() is not None:raise AssertionError('Desktop exited '+str(proc.returncode))
            if not debug:return (root/'ready.json').is_file()
            try:
                with urllib.request.urlopen(f'http://127.0.0.1:{port}/json/list',timeout=1)as resp:
                    return any(t.get('url','').startswith('https://editor.ark-architect.test/')for t in json.load(resp))
            except (OSError,ValueError):return False
        wait_for(started,50)
        if debug:
            browser=pw.chromium.connect_over_cdp(f'http://127.0.0.1:{port}',timeout=15000)
            # CDP can announce the navigation before the Playwright page has
            # committed its URL. Pump events while waiting for the isolated host.
            def window_ready():
                if proc.poll() is not None:raise AssertionError('Editor closed during attachment')
                for c in browser.contexts:
                    for p in c.pages:
                        if p.url.startswith('https://editor.ark-architect.test/'):return p
                browser.new_browser_cdp_session().detach()
            page=wait_for(window_ready,20)
            page.set_default_timeout(22000)
            page.on('pageerror',lambda e:issues.append(str(e)[:400]))
            page.on('console',lambda m:issues.append(m.text[:300]) if m.type=='error' else None)
            if dialogs:page.on('dialog',lambda d:(issues.append(d.message[:300]),d.dismiss()))
            wait_for(lambda:page.evaluate("()=>!!(window.arkReady || document.querySelector('#loading.failed'))"),25)
            if page.locator('#loading').count():raise AssertionError(page.locator('#loading').inner_text())
        yield proc,page,issues
    except Exception:
        for name in ('navigation.json','ready.json','startup-error.txt','requests.txt'):
            f=root/name
            if f.exists():print(name,f.read_text('utf-8')[:1200],flush=True)
        raise
    finally:
        if page:
            try:page.evaluate("()=>{chrome.webview.postMessage({action:'exitTest',id:999999})}")
            except Exception:pass
        if browser:
            try:browser.close()
            except Exception:pass
        try:proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait(timeout=5)
class DesktopPage:
    # WebView2's CSP disallows JavaScript eval. Use the same predicate in an
    # ordinary Playwright call instead of evaluating a string inside the page.
    def __init__(self,p): self.page=p
    def __getattr__(self,name):return getattr(self.page,name)
    def wait_for_function(self,expr,*,arg=None,timeout=45000):
        check=expr if arg is not None else '()=>!!('+expr+')'
        return wait_for(lambda:self.page.evaluate(check,arg),timeout/1000)
class Session:
    def __init__(self,pw,args):
        self.stack=contextlib.ExitStack()
        folder=self.stack.enter_context(tempdir())
        _,self.page,self.issues=self.stack.enter_context(editor(pw,folder,*args,dialogs=False))
    def close(self):
        self.stack.close()
        assert not self.issues,self.issues[:3]
def session(pw,width,height,*args):
    b=Session(pw,args)
    b.page.set_viewport_size({'width':width,'height':height})
    b.page.set_default_timeout(30000)
    return b,DesktopPage(b.page)

def info(p):
    return p.evaluate("""async ()=>({
     header:document.querySelector('#project').innerText,
     pieces:document.querySelector('#count').innerText,
     ms:Math.round(window.arkReady),
     frame:Math.round(window.arkFirstPaint),
     viewport:[innerWidth,innerHeight],
     native:(await arkAssets.send('stats')).groups,
     inline:arkAssets.stats().inline, failures:document.querySelector('#world').dataset.failures
    })""")
if __name__=='__main__':
    with tempdir() as folder, sync_playwright() as pw,editor(pw,folder,*sys.argv[1:])as(proc,p,issues):
        p.wait_for_timeout(700)
        print(info(p),issues,flush=True)
        p.screenshot(path=OUT/'native-first.png',animations='disabled')
        p.locator('#workspace').click()
        p.locator('#deskSummary .desk-rev').wait_for()
        p.screenshot(path=OUT/'native-workspace.png',animations='disabled')
        print(p.locator('#desk').inner_text()[:290])
        assert not issues,issues
