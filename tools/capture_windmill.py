"""Render the exported windmill styles with the isolated WebView2 editor.

Run node tools/export_windmill.mjs before python -B tools/capture_windmill.py.
No installed browser profile, live draft or game save is accessed.
"""
import argparse
import json
import math
import re
import shutil
from pathlib import Path

from group_templates import LIVE, ROOT, digest, editor, library_of, tempdir, sync_playwright, assert_open
from review_surfaces import STYLE, read, take

DEST = ROOT / 'outputs/方舟工坊实测/风车木屋外观设计'
SIZE = [1440, 1060]
# Stage axes are ARK XZY in cm. All designs share these fixed cameras.
CAMERAS = {
    'face': ('正面', [6100, 2070, 1720], [0, 1025, -75], 36),
    'rear': ('背面', [-6100, 2170, -1900], [0, 1030, -65], 36),
    'above': ('俯瞰', [4170, 5210, -3970], [0, 785, 0], 38),
}


def pose(eye, target, fov):
    aspect, near, far = SIZE[0]/SIZE[1], .5, 250000
    f = 1 / math.tan(math.radians(fov/2))
    p = [f/aspect, 0, 0, 0, 0, f, 0, 0, 0, 0, -(far+near)/(far-near), -1,
         0, 0, -2*near*far/(far-near), 0]
    return dict(eye=eye, target=target, fov=fov, aspect=aspect, clip=[near, far], zoom=1,
                up=[0, 1, 0], projection=p, type='PerspectiveCamera', file=None, sha256=None)


def capture(exe, dest, index):
    results = {'library': library_of(exe.parent).name, 'size': SIZE, 'samples': []}
    images = dest / '预览图'
    images.mkdir(exist_ok=True)
    with tempdir() as tmp, sync_playwright() as pw, editor(pw, Path(tmp)/'profile', '--empty', exe=exe) as (_, page, issues):
        scratch = Path(tmp)
        page.set_viewport_size(dict(width=1840, height=1170))
        page.locator('#grid').click()
        page.add_style_tag(content=STYLE.replace('1440px', f'{SIZE[0]}px').replace('1000px', f'{SIZE[1]}px'))
        for item in index['samples']:
            key = item['native']
            if (not re.fullmatch('[0-9a-f]{64}', key) or not re.fullmatch(r'[\w \-·—]+', item['file'])):
                raise ValueError('Invalid template file')
            for ext, h in [('.template', key), ('.json', item['hash'])]:
                src = dest / (item['file'] + ext)
                if digest(src) != h:
                    raise ValueError('文件与导出记录不符 ' + src.name)
                shutil.copyfile(src, scratch / (key + ext))
            page.locator('#open').click()
            page.locator('#skImport').check()
            page.locator('#file').set_input_files(scratch / (key + '.template'))
            page.locator('#dialog').wait_for(state='hidden', timeout=40000)
            page.mouse.move(10, 48)
            assert_open(page, scratch, item, issues)
            rec = dict(base=key, copy=False, n=item['n'], title=item['title'], shots={})
            for label, (_, eye, target, fov) in CAMERAS.items():
                camera = dict(**pose(eye, target, fov), skins=item['skins'])
                shot = take(page, scratch, rec, label, camera, SIZE)
                if (shot['skinDelta'] or shot['dyed'] != item['dyed'] or shot['materials']['missingImages']
                        or shot['pending'] or shot['failures'] or shot['skinFailures']):
                    raise ValueError(f"Template render mismatch {item['title']} {label}")
                filename = item['file'] + '-' + label + '.jpg'
                shutil.copyfile(scratch / shot['file'], images / filename)
                if digest(images / filename) != shot['sha256']:
                    raise ValueError(filename)
                rec['shots'][label] = {**shot, 'file': '预览图/' + filename}
            assert_open(page, scratch, item, issues)
            results['samples'].append(rec)
            print(item['title'], item['skins'], 'skins', item['dyed'], 'dyed', len(rec['shots']), 'views', flush=True)
    return results


def save(dest, name, text):
    tmp = dest / (name + '.part')
    tmp.write_text(text, encoding='utf-8')
    tmp.replace(dest / name)


def publish(dest, index, captures):
    manifest = {'shots': {k: v[0] for k, v in CAMERAS.items()}, 'styles': []}
    for item, rec in zip(index['samples'], captures['samples'], strict=True):
        if (item['native'] != rec['base'] or set(rec['shots']) != set(CAMERAS)
                or digest(dest / (item['file'] + '.template')) != item['native']
                or digest(dest / (item['file'] + '.json')) != item['hash']
                or any(digest(dest / row['file']) != row['sha256'] for row in rec['shots'].values())):
            raise ValueError('预览图和模板不匹配 ' + item['title'])
        manifest['styles'].append(dict(item, images={k: v['file'] for k, v in rec['shots'].items()}))
    data = json.dumps(manifest, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    save(dest, 'index.html', HTML.replace('__DATA__', data))


HTML = r"""<!doctype html>
<html lang="zh-CN">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>风车木屋 · 方舟建筑工坊</title>
<style>
*{box-sizing:border-box}body{color-scheme:dark;margin:0 auto;background:#0c151d;color:#ebf2ef;max-width:1820px;
padding:clamp(14px,3.4vw,60px);font:15px/1.6 "Segoe UI","Microsoft YaHei",sans-serif}
header,nav,section,footer,.line,.actions,.group,.palette{display:flex;align-items:center;flex-wrap:wrap}
header,nav,section,footer,.line{justify-content:space-between;gap:12px}
header{align-items:flex-end}h1,h2,p{margin:0}h1{font-size:clamp(26px,3vw,42px);font-weight:580;letter-spacing:.05em}
small,.eyebrow{font-size:12px;letter-spacing:.16em;color:#85dfc9}p,footer{color:#acbcc5;font-size:14px}
nav{margin:24px 0 15px;border-top:1px solid #2a3e4c;padding-top:16px}
.group{gap:3px;background:#15212c;padding:4px;border-radius:9px}
button,select,a{color:#a1e3d6;font:inherit;border:none;background:transparent;cursor:pointer;text-decoration:none}
button,select{color:#cfe0e6;padding:6px 16px;border-radius:6px;font-size:14px}
button[aria-pressed=true],button:hover{background:#a0e2d0;color:#102321}select{background:#233948}
a:hover{text-decoration:underline}a:focus-visible,button:focus-visible,select:focus-visible{outline:2px solid #ffe6a6}
main{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:clamp(10px,1.3vw,22px)}
article{display:flex;flex-direction:column;overflow:hidden;background:#13212c;border:1px solid #293d4d;border-radius:12px}
.shot{position:relative;background:#223442}.shot img{display:block;width:100%;aspect-ratio:1440/1060}
.shot span{position:absolute;top:12px;right:12px;border-radius:4px;padding:1px 7px;background:#112130aa;color:#e1eeed}
.shot:hover span{background:#0e262e}.body{display:flex;flex-direction:column;flex:1;gap:10px;padding:clamp(12px,1.2vw,22px)}
h2{font-size:21px;font-weight:560;display:inline}h2 small{margin-right:.65em;vertical-align:middle}
.body p{flex:1}.actions{gap:13px;font-size:14px}.actions a:first-child{background:#264644;padding:6px 11px;border-radius:5px}
.palette{gap:6px;margin:4px 0}.swatch{width:23px;height:23px;border:1px solid #fff3;border-radius:50%;display:inline-block;flex-shrink:0}
details{font-size:13px;color:#bcd0dc}summary{cursor:pointer}details .line{margin-top:6px;justify-content:flex-start}
section,footer{margin-top:24px;border-top:1px solid #2a3e4c;padding-top:17px}footer{font-size:13px}
main.pair{grid-template-columns:repeat(2,minmax(0,1fr))}main.pair .shot img{max-height:61vh;object-fit:contain}
main.pair .body{gap:6px}main:not(.pair) .line select,.pair .compare{display:none}
@media(max-width:1220px){main{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:670px){main,main.pair{grid-template-columns:1fr}.group button{padding:6px 11px}}
</style>
<header>
  <div><div class="eyebrow">方舟建筑工坊 &nbsp; / &nbsp; 外观设计</div><h1>风车木屋</h1></div>
  <p>长情 · 风车—1　｜　651 件构件的位置、朝向和模板内顺序均与原件一致</p>
</header>
<nav>
  <div id="modes" class="group" role="group" aria-label="对照方式">
    <button data-mode="gallery">四套方案</button><button data-mode="pair">双图对照</button>
  </div>
  <p>点击图片查看大图。双图模式可自由搭配原件和各方案。</p>
  <div id="views" class="group" role="group" aria-label="同步机位"></div>
</nav>
<main></main>
<template id="card">
  <article>
    <a class="shot" target="_blank" rel="noopener"><img alt=""><span>↗</span></a>
    <div class="body">
      <div class="line"><h2><small></small></h2><select></select></div>
      <p></p>
      <div class="palette"></div>
      <details><summary></summary></details>
      <div class="actions"><a class="hammer" download>模板锤 ↓</a><a class="edit" download>编辑文件 ↓</a>
        <button class="compare">与原件对照</button></div>
    </div>
  </article>
</template>
<section>
  <div><strong>原始风车</strong><p>原件副本与群分享的模板文件逐字节一致。导入工坊时请保留皮肤。</p>
    <details id="mods"><summary>查看所需的皮肤模组</summary></details>
  </div>
  <div id="original" class="actions"><a download>原始模板锤 ↓</a><a download>原始编辑文件 ↓</a></div>
</section>
<footer>
  <div>图片来自工坊重新导入模板锤后的同机位渲染。皮肤依赖对应模组，尚未在游戏内实测。</div>
  <div class="actions"><a href="方案清单.json">方案清单</a><a href="构件变化.json">构件变化</a>
    <a href="机位和渲染检查.json">渲染检查</a></div>
</footer>
<script>
const {shots,styles}=__DATA__
const main=document.querySelector('main'),views=document.querySelector('#views')
let mode='gallery',view='face',choice=[0,1]
function files(parent,s){
  const [hammer,edit]=parent.querySelectorAll('a')
  hammer.href=s.file+'.template'
  edit.href=s.file+'.json'
}
files(document.querySelector('#original'),styles[0])
const mods=new Map(styles.flatMap(s=>s.variants.map(v=>[v.mod,v.plugin])))
for(const [id,name] of mods){
  const p=document.createElement('p')
  p.textContent=name+' · '+id
  document.querySelector('#mods').append(p)
}
for(const [key,title] of Object.entries(shots)){
  const b=document.createElement('button')
  b.textContent=title
  b.dataset.view=key
  b.onclick=()=>{view=key;updateViews()}
  views.append(b)
}
for(const b of document.querySelectorAll('#modes button'))b.onclick=()=>{mode=b.dataset.mode;draw()}
function updateViews(){
  for(const b of views.children)b.setAttribute('aria-pressed',b.dataset.view===view)
  for(const article of main.children){
    const s=styles[article.dataset.index],link=article.querySelector('.shot'),img=link.querySelector('img')
    img.alt=s.name+' · '+shots[view]
    link.href=img.src=s.images[view]
  }
}
function card(i,side){
  const s=styles[i],article=document.querySelector('#card').content.firstElementChild.cloneNode(true)
  const el=selector=>article.querySelector(selector)
  article.dataset.index=i
  el('small').textContent=String(i).padStart(2,'0')
  el('h2').append(s.name)
  el('p').textContent=s.description
  const select=el('select')
  select.setAttribute('aria-label',side===0?'左图方案':'右图方案')
  styles.forEach((s,j)=>select.add(new Option(s.name,j)))
  select.value=i
  select.onchange=()=>{
    choice[side]=Number(select.value)
    article.replaceWith(card(choice[side],side))
    updateViews()
    main.children[side].querySelector('select').focus()
  }
  el('summary').textContent=s.skins+' 件带皮肤 · '+s.dyed+' 件染色 · '+s.dyes.length+' 色'
  el('details').append(i?'其中 '+s.skinChanged+' 件调整皮肤或变体，含 '+s.added+' 件新增皮肤。':'沿用原始皮肤，未染色。')
  for(const d of s.dyes){
    const chip=document.createElement('span'),row=document.createElement('div')
    chip.className='swatch'
    chip.style.backgroundColor=d.hex
    chip.title=d.name+' #'+d.id+' · '+d.count+' 个色区'
    row.className='line'
    row.append(chip.cloneNode(),chip.title)
    el('details').append(row)
    el('.palette').append(chip)
  }
  files(el('.actions'),s)
  el('.compare').onclick=()=>{
    mode='pair'
    choice=[0,i]
    draw()
    document.querySelector('nav').scrollIntoView({block:'nearest'})
  }
  return article
}
function draw(){
  for(const b of document.querySelectorAll('#modes button'))b.setAttribute('aria-pressed',b.dataset.mode===mode)
  main.classList.toggle('pair',mode==='pair')
  main.replaceChildren(...(mode==='pair'?choice:styles.slice(1).map((_,i)=>i+1)).map(card))
  updateViews()
}
draw()
</script>
</html>"""


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--exe', type=Path, default=LIVE)
    p.add_argument('--dest', type=Path, default=DEST)
    p.add_argument('--reuse', action='store_true', help='Use existing, hash-verified screenshots')
    opts = p.parse_args()
    dest = opts.dest.resolve()
    index = read(dest / '方案清单.json')
    stats = '机位和渲染检查.json'
    if opts.reuse:
        captures = read(dest / stats)
    else:
        captures = capture(opts.exe.resolve(), dest, index)
        save(dest, stats, json.dumps(captures, ensure_ascii=False, indent=2))
    publish(dest, index, captures)
    print(dest / 'index.html')
