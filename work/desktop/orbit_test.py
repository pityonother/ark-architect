"""Repeat a camera drag on Wikily #2054 after loading/switching to Tek. No production profile."""
from host_test import editor,tempdir,wait_for,sync_playwright,ROOT,OUT
import argparse,hashlib,json,os,statistics,base64
from pathlib import Path

DRAG="""async ({x,y,frames,travel,readback})=>{
 const c=document.getElementById('world'), gl=c.getContext('webgl2'),start=await arkAssets.send('stats')
 const pointerId=window.orbitPointer??1
 const times=[],lag=[],trace=[],widths=[],quality=new Set(),hints=new Set(),waits=[],sample=new Uint8Array(4)
 const originals={},keys=['drawElementsInstanced','drawArraysInstanced','drawElements','drawArrays']
 let draws=0,triangles=0
 for(const name of keys){
    const orig=originals[name]=gl[name]
    gl[name]=function(...args){
       if(args[0]===gl.TRIANGLES){
        const n=name.includes('Elements')?args[1]:args[2]
        triangles+=n*(name.endsWith('Instanced')?args.at(-1):1)/3
       }
       draws++
       return orig.apply(this,args)
    }
 }
 try{
   const w=c.clientWidth,base=performance.now()
   for(let i=0;i<=frames;i++){
     const t=await new Promise(requestAnimationFrame)
     const begin=performance.now()
     if(readback)gl.readPixels(1,1,1,1,gl.RGBA,gl.UNSIGNED_BYTE,sample)
     waits.push(performance.now()-begin)
     if(i>0)lag.push(t-times.at(-1))
     times.push(t)
     trace.push([draws,triangles])
     widths.push(gl.drawingBufferWidth)
     draws=triangles=0
     const dx=travel*Math.sin(2*Math.PI*i/frames),dy=.06*travel*Math.sin(4*Math.PI*i/frames)
     c.dispatchEvent(new PointerEvent('pointermove',{bubbles:true,clientX:x+dx,clientY:y+dy,buttons:1,pointerId,pointerType:'mouse',isPrimary:true}))
     const hint=document.querySelector('#motionStatus')
     if(hint&&!hint.hidden)hints.add(hint.innerText)
     quality.add(c.dataset.motion||'original')
   }
 }finally{for(const k of keys)gl[k]=originals[k]}
 const end=await arkAssets.send('stats')
 const smooth=lag.slice(Math.min(12,Math.floor(frames/4))).filter(d=>d>0).sort((a,b)=>a-b)
 const percentile=(v,q)=>v[Math.min(v.length-1,Math.floor(v.length*q))]
 const median=v=>percentile(v.sort((a,b)=>a-b),.5)
 const count=trace.slice(12).map(x=>x[0])
 return {
    gpu:gl.getParameter(gl.getExtension('WEBGL_debug_renderer_info').UNMASKED_RENDERER_WEBGL),
    w:c.clientWidth,h:c.clientHeight,dpr:devicePixelRatio,backbuffer:[Math.min(...widths),Math.max(...widths)],msaa:gl.getParameter(gl.SAMPLES),
    frames,elapsed:times.at(-1)-times[0],fps:1000*smooth.length/smooth.reduce((a,b)=>a+b,0),
    p50:median(smooth),p95:percentile(smooth,.95),over50:smooth.filter(x=>x>50).length,readback,waitMs:median(waits.slice(12)),
    draws:median(count),triangles:Math.round(median(trace.slice(12).map(x=>x[1]))),empty:count.filter(x=>!x).length,
    hint:[...hints].slice(0,6),mode:[...quality],
    bytes:end.readBytes-start.readBytes,requests:end.requests-start.requests,errors:end.errors-start.errors,
    pending:+c.dataset.pending,filters:document.getElementById('stage').dataset.light
 }
}"""
def settle(p,delay=570):
    wait_for(lambda:p.evaluate("()=>document.getElementById('world').dataset.pending==='0' && document.getElementById('world').dataset.motion!=='moving'"),45)
    p.wait_for_timeout(delay)
    assert p.locator('#world').get_attribute('data-failures')=='0'
def current(p):
    return p.evaluate("()=>JSON.parse(JSON.parse(localStorage.getItem('ark-architect:local:1')).templateText)")
def use_house(p,tek=True):
    q=lambda k:p.locator('#'+k)
    q('samples').click();q('ex1').click()
    p.locator('#project:has-text("typical modern")').wait_for()
    settle(p)
    if tek:
        q('wholeTier').click();q('newTier').select_option('泰克');q('convert').click()
        q('dialog').wait_for(state='hidden')
        settle(p)
    rows=current(p)['entries']
    assert len(rows)==390
    if tek:assert sum('BP_Roof_Half_Tek_C' in e['structure']for e in rows)==42
def light(p,key,plain=False):
    p.locator('#look').click()
    if plain:p.locator('#plain').click()
    p.locator('#'+key).click();p.locator('#lookClose').click()
    p.mouse.move(4,4)
    settle(p,800)
def snap(p,where):
    raw=p.evaluate("()=>document.getElementById('world').toDataURL().slice(22)")
    where.write_bytes(base64.b64decode(raw))
def orbit(p,n=96,readback=False):
    p.evaluate("""()=>{document.querySelector('#world').addEventListener('pointerdown',e=>window.orbitPointer=e.pointerId,{capture:true,once:true})}""")
    b=p.locator('#world').bounding_box()
    x=round(b['x']+b['width']*.52);y=round(b['y']+b['height']*.35)
    p.mouse.move(x,y)
    p.wait_for_timeout(170)
    p.mouse.down()
    try:row=p.evaluate(DRAG,dict(x=x,y=y,frames=n,travel=b['width']*.22,readback=readback))
    finally:p.mouse.up()
    p.mouse.move(1,1);settle(p)
    row['restored']=p.evaluate("""()=>{const c=document.getElementById('world');return [c.width,c.height,c.dataset.motion||'original',document.querySelector('#motionStatus')?.hidden]}""")
    assert row['draws']>0 and row['triangles']>0 and not row['errors'] and not row['pending'],row
    return row
def run(args):
    folder=OUT/('motion-'+args.name)
    folder.mkdir(exist_ok=True,parents=True)
    rows=[]
    with tempdir()as root,sync_playwright()as pw,editor(pw,root,'--empty')as(proc,p,issues):
        p.set_viewport_size({'width':args.width,'height':args.height})
        use_house(p)
        t=current(p);project=hashlib.sha256(json.dumps(t,sort_keys=True).encode()).hexdigest()
        print('House',t['name'],len(t['entries']),project,flush=True)
        for key in args.lights:
            light(p,'studio' if key=='plain' else key,key=='plain')
            snap(p,folder/(key+'-start.png'))
            for i in range(args.trials):
                row=orbit(p,args.frames,args.readback)
                rows.append(dict(light=key,trial=i+1,project=project,**row))
                print(key,i+1,'FPS',round(row['fps'],1),'p50/p95',round(row['p50'],1),round(row['p95'],1),'tris',row['triangles'],'draws',row['draws'],'loads',row['bytes'],'buffer',row['backbuffer'],'modes',row['mode'],flush=True)
                (folder/'profile.json').write_text(json.dumps(rows,ensure_ascii=False,indent=1),encoding='utf-8')
                assert current(p)==t and not issues,issues
            snap(p,folder/(key+'-end.png'))
        print('PASS same template, no failed textures or script errors',flush=True)
if __name__=='__main__':
    os.environ.setdefault('ARK_V2_EXE',str(ROOT/'outputs/ARK-Architect-V2/ARK Architect.exe'))
    cli=argparse.ArgumentParser()
    cli.add_argument('--name',default='baseline')
    cli.add_argument('--lights',nargs='+',choices=('studio','day','night','plain'),default=['studio','day'])
    cli.add_argument('--trials',type=int,default=3);cli.add_argument('--frames',type=int,default=96)
    cli.add_argument('--readback',action='store_true',help='Force a one-pixel GPU read after each draw for a separate pipeline diagnostic')
    cli.add_argument('--width',type=int,default=2560);cli.add_argument('--height',type=int,default=1360)
    args=cli.parse_args()
    assert args.name.replace('-','').isalnum() and args.frames>20 and args.trials>0
    run(args)
