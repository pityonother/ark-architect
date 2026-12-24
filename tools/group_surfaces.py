"""python -B tools/group_surfaces.py final views
Arguments accept shot directories or summary.json paths. Framing is optional.
"""
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parents[1] / 'work/output/mat-pass'
OLD = HERE.with_name('video-check')
OUT = HERE.parents[2] / 'outputs/方舟工坊实测/长情群分享/材质升级对照'
NAMES = {
    16: '风车木屋', 15: '简约现代住宅', 1: '灯笼廊桥 · 三段灯架', 2: '灯笼廊桥 · 单段',
    8: 'BOSS 台', 6: 'BOSS 台', 3: '三塔宫殿', 12: '哨塔', 13: '木色小屋',
    11: '古风宅院 · 天花版', 10: '古风宅院 · 地基版', 14: '海洋小木屋',
    4: '粉树双层平台', 9: '高架圆形树屋', 5: '畸变 · 双圆台', 7: '英文版战斗平台',
}
NOTES = {
    16: '先看风叶下方的深色木梁、米色外墙和环形栏杆。副本加深了风叶边框，配色只能按画面近似，选择「新版」可查看作者原件。后半段的庭院需要另行布置。原片受沙漠阳光影响，墙面比工坊里的更暖。',
    15: '重点比较转角玻璃和悬挑楼板。开头的样房与后半段成品配色不同，文件内的皮肤记录集中在玻璃。',
    1: '副本保留原有 6 件外观，按 +1 中的灯位补入 24 盏灯笼，沿用变体 3 和 1.5 倍缩放。单看灯架即可核对灯距和大小，完整桥面、屋顶及景观未随文件保存。01:34 作者刚设置第一盏灯，右图展示全部补完的状态。',
    2: '这个单元含两排各 4 盏灯笼，均为变体 3、1.5 倍大小。它提供了三段灯架副本所用的外观参数。',
    3: '比较中央塔和两侧亭子的层次。独立《哨塔》的 183 件构件都能在中塔定位，塔身对应的皮肤可在哨塔副本里逐件查看。',
    12: '01:32 的单塔是紫色预览，只能确认结构。皮肤依据来自 01:14 宫殿对应的 00099 模板。独立塔的 183 件都能对齐中央塔，副本沿用其中 133 件的皮肤，另外 50 件保留基础外观。',
    13: '00:34 木色版的双塔和出檐能对齐，工坊木纹偏灰，原片阴影更深。00:57 的浅色房屋仅供比较同一轮廓的另一种搭配。',
    11: '先对齐台阶和正门，再看两翼屋檐。原件只有 5 件带外观记录，完整的屋面搭配无法从这份文件推断。',
    10: '先比较入口和屋顶，地基与教程里的天花底座另行核对。这一份未保存皮肤记录。',
    14: '新版采用本机 DevKit 模型补齐第 62 件金属海洋平台，包含 4 块甲板和 4 个压载舱，预览仍有简化。模板未保存皮肤，尚未找到能同时对上甲板、长屋和侧边留白的原片。',
    4: '切到「走廊内部」检查平台间距和花瓣范围。外部树冠与放射状支架可作为下一步定位线索。',
    9: '按模板署名 Du 展示。核对底层楼梯、上层环廊和中间的留空，视频里的树木只作场景参考。',
    5: '按模板署名 Du 展示。请同时核对双圆台、单侧锥顶和外圈立柱，洞穴场景相似不足以认定为同一作品。',
    7: '署名 Du 的独立作品。检查中心传送器、星纹铺地和侧向引桥，与另外两份中文 BOSS 台分开查看。',
}
NOTES[8] = NOTES[6] = '两份文件属于同一座 BOSS 台。对齐后 1,263 件重合，1,356 件版另有 60 件墙及三角墙、33 根柱。在标题旁切换文件可以核对顶冠差异，重合件不重复叠加。原片仰视能看见亮色反射，工坊的镀铬底面反射了深色展厅，明显偏暗。'


def read(p):
    return json.loads(p.read_bytes())


def old_rows():
    rows = read(OLD / 'surface-cues.json')
    for row in rows:
        for bv, sec, _ in row['clips']:
            if not re.fullmatch('BV[a-zA-Z0-9]{10}', bv) or type(sec) is not int or sec < 0:
                raise ValueError('Invalid reference')
    return rows


def build(summary, out, framing=None):
    if not summary.exists():
        raise FileNotFoundError(summary)
    shotlog = read(summary)
    if not shotlog['complete'] or shotlog['size'] != [1440, 1000]:
        raise ValueError('拍摄未完成或分辨率不一致')
    baseline = read(OLD / 'workshop/cameras.json')
    refs = {r['index']: r for r in baseline['samples']}
    for r in read(OLD / 'workshop/cameras-x.json')['samples']:
        refs[r['index']]['shots'].update(r['shots'])
    rows, files = {}, {}

    def image(folder, version, rec):
        name = rec['file']
        if not re.fullmatch(r'[a-z0-9-]+\.jpg', name):
            raise ValueError(name)
        key = '图/' + version + '/' + name
        src = folder / name
        if key in files or hashlib.sha256(src.read_bytes()).hexdigest() != rec['sha256']:
            raise ValueError('重复或损坏的截图 ' + key)
        files[key] = src
        details = {}
        if version != '旧版':
            if any(rec[k] for k in ('pending', 'failures', 'skinFailures')) or rec['materials']['missingImages']:
                raise ValueError('画面尚未加载完整 ' + key)
            details = dict(channels=rec['materials']['distinctTextures'], dyed=rec['dyed'])
        return dict(file=key, skins=rec['skins'], **details)

    for row in old_rows():
        k = row['id']
        shots = refs[k]['shots']
        fields = ('id', 'title', 'n', 'status', 'confirmed', 'clips', 'view', 'film')
        old = {a: image(OLD / 'workshop', '旧版', v) for a, v in shots.items()}
        rows[k] = dict({f: row[f] for f in fields}, name=NAMES[k], note=NOTES[k], frames={},
                       images=dict(old=old, new={}, copy={}))
    if set(rows) != set(range(1, 17)) or len(files) != 77:
        raise ValueError('原始核对清单不完整')
    for k, other, sec in [(1, 2, 94), (12, 3, 74)]:
        clip = next(c for c in rows[other]['clips'] if c[1] == sec)
        assert clip[0] == rows[k]['clips'][0][0]
        if not any(c[1] == sec for c in rows[k]['clips']):
            rows[k]['clips'].insert(1, clip)
    for r in shotlog['samples']:
        k, extra = r['index'], r['copy']
        ref, row = refs[k], rows[k]
        assert r['base'] == ref['native'] and r['n'] == row['n']
        assert extra == (r['native'] != ref['native']) and not r.get('error')
        if extra:
            assert k in (1, 12, 16)
        dest = row['images']['copy' if extra else 'new']
        assert not dest
        for a, v in r['shots'].items():
            origin = ref['shots'][a]
            assert v['referenceSha256'] == origin['sha256'] and v['reference'] == origin['file']
            assert v['rendered'] == r['n'] and v['scale'] == 1
            for key in ('eye', 'target', 'up', 'projection', 'clip', 'aspect', 'zoom'):
                assert v['cameraDelta'][key] <= (1e-3 if key in ('eye', 'target') else 1e-8)
            dest[a] = image(summary.parent, '副本' if extra else '新版', v)
    assert len(files) == shotlog['expected'] + 77
    for k, row in rows.items():
        ims = row['images']
        if not shotlog['quick']:
            assert ims['new'].keys() == ims['old'].keys()
            if k in (1, 12):
                assert ims['copy']
        if ims['copy']:
            assert ims['copy'].keys() == ims['new'].keys()
        if k == 16 and not ims['copy']:
            row['note'] = '先看风叶下方的木梁、外墙和环形栏杆。本次复拍未附参考配色。'
        if k == 14 and shotlog['quick']:
            row['note'] = '先核对方形甲板、长屋与另一侧的留白。模板没有保存皮肤记录，目前没有找到三处都匹配的实景。'
        if not ims['new']:
            row['note'] += ' 快速预览只列出部分新版机位。这份模板当前显示旧版存档。'
    film_names = {}
    film_library = None
    if framing:
        film = read(framing)
        assert film['complete'] and film['framingOnly'] and film['size'] == [1600, 900]
        film_library = film['library']
        assert film_library == shotlog['library']
        lookup = {(r['index'], r['copy']): r for r in shotlog['samples']}
        pairs = {}
        for rec in film['samples']:
            k, copy = rec['index'], rec['copy']
            base = lookup[k, copy]
            assert all(base[f] == rec[f] for f in ['base', 'n', 'title'])
            if base['native'] != rec['native']:
                raise ValueError('原片机位与常规机位所用的模板版本不同 ' + rec['title'])
            for name, f in rec['shots'].items():
                assert re.fullmatch('film[0-9]+', name)
                sec = int(name[4:])
                assert f['filmSecond'] == sec
                assert rows[k]['status'] != '待确认'
                assert any(c[1] == sec for c in rows[k]['clips'])
                assert f['rendered'] == base['n'] and f['scale'] == 1
                ref = next(iter(base['shots'].values()))
                assert f['skins'] == ref['skins']
                dest = rows[k]['images']['copy' if copy else 'new']
                assert name not in dest
                dest[name] = image(framing.parent, '原片构图', f)
                dest[name]['resolution'] = ' × '.join(map(str, film['size']))
                rows[k]['frames'][sec] = name
                film_names[name] = f'原片 {sec // 60:02}:{sec % 60:02}'
                pairs.setdefault((k, name), {})[copy] = f
        assert sum(len(v) for v in pairs.values()) == film['expected']
        for (k, name), pair in pairs.items():
            if not rows[k]['images']['copy']:
                assert set(pair) == {False}
                continue
            a, b = pair[False], pair[True]
            assert a['type'] == b['type']
            for field in ('eye', 'target', 'up', 'projection', 'clip'):
                assert max(abs(x - y) for x, y in zip(a[field], b[field], strict=True)) < 1e-3
    payload = dict(rows=list(rows.values()), quick=shotlog['quick'], total=len(files),
                   old=baseline['library'], new=shotlog['library'], film=film_library, angles=film_names)
    for filename, src in files.items():
        target = out / filename
        target.parent.mkdir(exist_ok=True, parents=True)
        if not target.exists() or target.read_bytes() != src.read_bytes():
            shutil.copyfile(src, target)
    encoded = json.dumps(payload, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    tmp = out / 'index.html.tmp'
    tmp.write_text(PAGE.replace('__DATA__', encoded), encoding='utf-8')
    tmp.replace(out / 'index.html')
    print(out / 'index.html', len(rows), '份模板', len(files), '张截图',
          sum(len(r['clips']) for r in rows.values()), '个时间点')


PAGE = r"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>长情群分享 · 材质升级对照</title><link rel="icon" href="data:,">
<style>
:root{color-scheme:dark;--bg:#101618;--panel:#192124;--line:#324045;--text:#edf3f3;--dim:#a4b4ba;--jade:#95e2cc;--gold:#f5c88d}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:14px/1.55 "Microsoft YaHei UI",system-ui,sans-serif;font-variant-numeric:tabular-nums}
button,a{font:inherit;color:inherit;cursor:pointer;text-decoration:none}button{border:1px solid var(--line);border-radius:6px;background:#202a2e;padding:5px 10px;white-space:nowrap}
button:hover{border-color:#7d969e;background:#2b393e}button[aria-pressed=true]{color:var(--jade);background:#203a37;border-color:#49766a}
[hidden]{display:none!important}a{color:var(--jade)}a:hover{text-decoration:underline}small,footer,.dim{font-size:12px;color:var(--dim)}b{font-weight:600}
.line,header,.swap,.flex,.choices{display:flex;align-items:center;gap:7px;flex-wrap:wrap}.line,header,.swap{justify-content:space-between}
header{min-height:55px;padding:8px 21px;border-bottom:1px solid var(--line)}header strong{font-size:16px;letter-spacing:.5px}header em{font-style:normal;color:var(--jade);padding-right:14px;margin-right:14px;border-right:1px solid var(--line)}
.body{display:grid;grid-template-columns:224px minmax(0,1fr);max-width:2360px;margin:auto}
nav{padding:10px;overflow:auto;position:sticky;top:0;height:calc(100vh - 55px);border-right:1px solid var(--line);scrollbar-width:thin;scrollbar-color:#3a4a4f transparent}
nav button{display:flex;align-items:center;gap:10px;text-align:left;border:1px solid transparent;background:none;width:100%;padding:5px;margin:1px 0}
nav button img{width:60px;aspect-ratio:1.44;object-fit:contain;background:#0a0e0f;border-radius:4px}nav button span{font-size:13px;min-width:0;overflow:hidden;text-overflow:ellipsis}nav small{display:block;font-size:11px}
main{min-width:0;padding:14px 20px 24px}.quick{margin-bottom:13px;gap:6px;font-size:13px}.quick b{font-weight:500;color:var(--dim);margin-right:5px}.quick button::before{content:'▶';font-size:9px;margin-right:6px;color:var(--jade)}
h1{font-size:clamp(20px,1.6vw,29px);line-height:1.4;margin:0 3px 0 0}.title{margin-bottom:12px}.title .flex{gap:9px}.title button{font-size:13px}
#match{color:var(--gold);font-size:12px;border:1px solid currentColor;border-radius:5px;padding:1px 6px}#match.ok{color:var(--jade)}
.pair{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:14px}
article{border:1px solid var(--line);border-radius:10px;background:var(--panel);overflow:hidden}
.swap{min-height:51px;padding:8px 12px;font-size:13px}.swap button,.choices button{font-size:12.5px;padding:4px 8px}
.screen{display:grid;place-items:center;width:100%;aspect-ratio:1.44;max-height:calc(100svh - 335px);min-height:240px;overflow:hidden;background:#080e10;grid-template-columns:minmax(0,1fr);grid-template-rows:minmax(0,1fr)}
.pair.film .screen{aspect-ratio:16/9}
.screen a,iframe,.screen img{display:block;width:100%;height:100%;object-fit:contain;border:0;min-height:0}
.screen a{cursor:zoom-in}.screen .load{text-align:center;padding:20px;max-width:100%}.load b,.load small{display:block}
.load b{margin:5px 0 16px;font-size:clamp(16px,1.6vw,26px);font-weight:500;letter-spacing:.3px}.load small{margin:12px 0}
button.primary{padding:8px 19px;font-size:14px;border:0;background:var(--jade);color:#112a26;font-weight:600}button.primary:hover{background:#b4f7e4}
.choices{padding:10px 12px;gap:6px}.choices:empty{display:none}.choices button{display:inline-flex;gap:6px;align-items:center}
.choices span{color:var(--jade);font-size:12px}.foot{padding:0 12px 10px;color:var(--dim);font-size:12px}
.notes{padding:15px 5px 10px;line-height:1.8;color:#d1dcdf}.notes b{display:block;margin-bottom:4px;color:var(--jade);font-size:13px}
footer{border-top:1px solid var(--line);padding-top:11px;margin-top:4px;line-height:1.9}summary{cursor:pointer}details{overflow-wrap:anywhere}
@media(min-width:1850px){.body{grid-template-columns:255px minmax(0,1fr)}nav button span,.swap,.swap button,.choices button,nav small,.title button{font-size:14px}nav button img{width:68px}.notes,body{font-size:16px}}
@media(max-width:1210px){.body{grid-template-columns:186px minmax(0,1fr)}nav{padding:6px}nav button{gap:6px}nav button img{width:43px}main{padding:12px}.pair{gap:10px}.swap{padding:7px 9px}.swap button,.choices button{padding:4px 7px}.quick b{display:none}}
@media(max-width:1030px){.body{display:block}nav{display:flex;height:auto;position:static;gap:4px;border-bottom:1px solid var(--line);padding:4px}nav button{flex:0 0 173px;padding:4px;min-width:0}header{min-height:42px;padding:9px}.quick{margin-bottom:10px}.screen{max-height:none}}
@media(max-width:775px){.pair{grid-template-columns:1fr}header small,.title .dim{display:none}.quick{flex-wrap:nowrap;overflow:auto;padding-bottom:5px}.quick button{font-size:12px}main{padding:9px}.screen{min-height:205px}.title .flex{gap:6px}.title button{font-size:12px;padding:4px 7px}.notes{gap:14px}nav button{flex-basis:158px}}
</style></head><body>
<header><strong><em>方舟建筑工坊</em>长情群分享 · 材质升级对照</strong><small id="totals"></small></header>
<div class="body"><nav aria-label="15 组作品" id="list"></nav><main>
<div class="quick flex" id="focus"><b>直达原片</b></div>
<div class="line title"><div class="flex"><h1 id="heading"></h1><span id="match"></span><span id="meta" class="dim"></span></div>
<div class="flex"><div class="flex" id="related"></div><button id="prev">← 上一组</button><button id="next">下一组 →</button></div></div>
<section class="pair" id="screens">
<article><div class="swap"><div class="flex" id="left"></div><a id="ref" target="_blank" rel="noopener noreferrer"></a></div>
<div class="screen" id="video"></div><div class="choices" id="times"></div><div class="foot" id="clip"></div></article>
<article><div class="swap"><b>工坊实拍</b><div class="flex" id="versions"></div></div>
<div class="screen"><a id="zoom" target="_blank" rel="noopener" title="查看原尺寸截图"><img id="image"></a></div>
<div class="choices" id="angles"></div><div class="foot"><span id="counts"></span><div id="framing" style="color:var(--gold)"></div></div></article></section>
<section class="pair notes"><div><b id="filmTitle"></b><span id="film"></span></div><div><b>工坊核对要点</b><span id="note"></span></div></section>
<div class="line" style="margin:0 5px 14px"><span id="channels" class="dim"></span><a id="template" download hidden>保存副本 .template</a></div>
<footer>
<span id="range"></span>皮肤匹配数只表示已载入的外观件数。副本的游戏内效果待验证。<br>
点击时间点才会联网加载 B 站官方静音播放器。如未定位，请按标注时间拖动进度条或点「打开原片」。点击工坊图查看原图，左右方向键切换作品。
<details><summary>查看核对范围和工坊版本</summary><div id="stats"></div></details></footer>
</main></div>
<script>
'use strict'
const data=__DATA__, rows=data.rows, groups=rows.filter(r=>r.id!==6)
const $=id=>document.getElementById(id), put=(id,text)=>$(id).textContent=text
const fmt=n=>Number(n).toLocaleString('zh-CN'), pad=n=>String(n).padStart(2,'0'), time=t=>pad(Math.floor(t/60))+':'+pad(t%60)
const labels={...data.angles,iso:'透视',xp:'＋X 侧',xm:'−X 侧',front:'正投影',top:'俯视',back:'背面',walkway:'走廊内部'}
const quick=[[16,2,'风车'],[1,61,'灯架'],[1,94,'灯笼缩放'],[12,74,'宫殿中塔'],[12,92,'独立哨塔']]
if(data.angles.film6)quick.splice(1,0,[16,6,'木梁'])
const present=x=>Object.keys(x).length>0, best=q=>present(q.images.copy)?'copy':present(q.images.new)?'new':'old'
const first=(q,k)=>q.images[k][q.view]?q.view:Object.keys(q.images[k])[0]
const lookup=id=>rows.find(q=>q.id===id)
function el(tag,parent,text){const n=document.createElement(tag);if(text!=null)n.textContent=text;parent.append(n);return n}
function button(parent,text,handler,on){const b=el('button',$(parent),text);b.onclick=handler;if(on!==undefined)b.setAttribute('aria-pressed',on);return b}
function press(id,key){for(const b of $(id).children)if(b.tagName==='BUTTON')b.setAttribute('aria-pressed',String(b.dataset.key===String(key)))}
function option(parent,key,text,handler){const b=button(parent,text,handler);b.dataset.key=key;return b}
const version=v=>({old:'旧版',new:'新版',copy:r.id===16?'参考配色':'皮肤补全'})[v]
let r, angle, current, videoMode, clipIndex
put('totals',(data.quick?'快速预览　·　':'')+'15 组作品　/　16 份模板　·　'+data.total+' 张工坊图')
put('range','旧版与新版共用的 '+rows.reduce((n,q)=>n+Object.keys(q.images.old).filter(k=>q.images.new[k]).length,0)+' 个机位均保持相机参数一致。'+(data.film?'标有原片时间的机位按视频画面估算，光照与透视可能不同。':''))
put('stats','9 份原片对应，2 份只核对共用主体，5 份尚待确认。BOSS 台两份文件合并为一组。旧版 '+data.old+'，新版 '+data.new+'。'+(data.film&&data.film!==data.new?'原片构图使用 '+data.film+'。':''))
for(const q of groups){
 const b=option('list',q.id,'',()=>show(q.id)), source=best(q)
 const img=el('img',b);img.src=q.images[source][first(q,source)].file;img.alt=''
 const span=el('span',b,q.name);el('small',span,q.id===8?'同一主体 · 2 份模板':fmt(q.n)+' 件 · '+q.status)
 b.title=q.id===8?'boss台1356建筑 / BOOS台':q.title
}
for(const [id,sec,label] of quick){
 const b=option('focus',id+'@'+sec,label+' '+time(sec),()=>show(id,sec,true))
 b.dataset.jump=id+'@'+sec
}
function setHash(){
 const stamp=r.id+'@'+r.clips[clipIndex][1]
 try{history.replaceState(null,'','#'+stamp)}catch{}
 press('focus',stamp)
}
function paint(){
 const f=r.images[current][angle]
 $('screens').className=data.angles[angle]?'pair film':'pair'
 $('image').src=$('zoom').href=f.file
 $('image').alt=r.name+' · '+version(current)+' · '+labels[angle]
 put('counts',version(current)+' · '+fmt(r.n)+' 件构件 · 载入皮肤 '+fmt(f.skins)+' 件 · '+labels[angle]+' · '+(f.resolution||'1440 × 1000'))
 const d=f.channels
 put('channels',d?'当前场景各通道使用的贴图数　底色 '+d.map+'　法线 '+d.normalMap+'　粗糙度 '+d.roughnessMap+'　金属度 '+d.metalnessMap+'　遮蔽 '+d.aoMap+'　·　染色构件 '+fmt(f.dyed)+' 件':'旧版未记录分通道统计')
 const relative={1:'皮肤补全/灯笼廊桥-灯架补全版',12:'皮肤补全/哨塔-皮肤补全版',16:'原片参考配色/风车木屋-参考配色'}[r.id]
 $('template').hidden=current!=='copy'||!relative||location.protocol!=='file:'
 if(!$('template').hidden)$('template').href='../'+relative+'.template'
 put('framing',data.angles[angle]?'按原片构图估计的近似机位。切到旧版会回到新旧工坊共用机位。':'')
 press('versions',current);press('angles',angle)
 if(videoMode!=='video'){
  const item=r.images[videoMode][angle]
  $('video').replaceChildren()
  const a=el('a',$('video'));a.href=item.file;a.target='_blank';a.rel='noopener';a.title='查看原尺寸截图'
  const img=el('img',a);img.src=item.file;img.alt=r.title+' · '+version(videoMode)
  put('clip',version(videoMode)+' · 原件 · 载入皮肤 '+fmt(item.skins)+' 件 · '+labels[angle]+' · 两侧机位联动')
 }
}
function setVersion(k){
 current=k
 const available=Object.keys(labels).filter(a=>r.images[k][a]&&(videoMode==='video'||r.images[videoMode][a]))
 if(!available.includes(angle))angle=available.includes(r.view)?r.view:available[0]
 $('angles').replaceChildren()
 for(const a of available)option('angles',a,labels[a],()=>{angle=a;paint()})
 for(const b of $('versions').children)b.disabled=b.dataset.key===videoMode&&$('versions').children.length>1
 paint()
}
function leftImage(k){
 videoMode=k;press('left',k)
 $('times').hidden=true
 if(k==='old'&&present(r.images.new))current='new'
 else if(current===k)current=present(r.images.copy)?'copy':'old'
 setVersion(current)
}
function clip(j,load,follow=true){
 videoMode='video';clipIndex=j;setHash()
 $('times').hidden=false
 const [bv,t,caption]=r.clips[j]
 $('ref').href='https://www.bilibili.com/video/'+bv+'/?t='+t
 put('ref','打开原片 '+time(t)+' ↗')
 const video=$('video');video.replaceChildren()
 press('left','video');press('times',j)
 if(follow){
  const frame=r.frames[t]
  if(frame){angle=frame;current=best(r)}
  else if(data.angles[angle])angle=first(r,current)
 }
 setVersion(current)
 const warning=r.status==='待确认'?'候选片段，尚未确认同款':r.status==='共用主体'?'仅确认共用主体':caption==='相似场景'?'仅供布局参考':'原片对应'
 put('clip',warning+' · '+bv+' · '+time(t)+' '+caption)
 if(load){
  const f=el('iframe',video);f.allowFullscreen=true;f.title='长情 · '+caption+' '+time(t)
  f.src='https://player.bilibili.com/player.html?bvid='+bv+'&page=1&autoplay=0&muted=1&danmaku=0&t='+t
 }else{
  const box=el('div',video);box.className='load'
  el('small',box,warning+'　/　'+bv)
  el('b',box,time(t)+'　'+caption)
  const b=el('button',box,'▶　加载 B 站原片');b.className='primary';b.id='load';b.onclick=()=>clip(j,true,false)
  el('small',box,'点击后联网 · 默认静音')
 }
}
function show(id,t,load=false){
 r=lookup(id)||rows[0];videoMode='video'
 const gid=r.id===6?8:r.id
 press('list',gid)
 $('list').querySelector('[aria-pressed=true]').scrollIntoView({block:'nearest',inline:'nearest'})
 window.scrollTo(0,0)
 put('heading',r.name);put('match',r.status);$('match').className=r.confirmed?'ok':''
 put('meta',r.title+' · '+fmt(r.n)+' 件')
 put('filmTitle',r.confirmed?'原片观察':r.status==='待确认'?'候选镜头 · 作品尚未确认':'原片观察 · 仅确认共用主体')
 put('film',r.film);put('note',r.note)
 for(const k of ['left','related','versions','times'])$(k).replaceChildren()
 if(gid===8){
  for(const [key,txt] of [[8,'含顶冠 · 1,356 件'],[6,'共用主体 · 1,263 件']])button('related',txt,()=>show(key),r.id===key)
 }else{
  const link={1:[2,'看单段灯架'],2:[1,'看三段灯架'],3:[12,'看独立哨塔'],12:[3,'看三塔宫殿'],10:[11,'看天花版'],11:[10,'看地基版']}[r.id]
  if(link)button('related',link[1],()=>show(link[0]))
 }
 option('left','video',r.status==='待确认'?'候选原片':'B 站原片',()=>clip(clipIndex,true))
 option('left','old','旧版对照',()=>leftImage('old'))
 if(present(r.images.copy))option('left','new','新版原件',()=>leftImage('new'))
 for(const k of ['old','new','copy'])if(present(r.images[k]))option('versions',k,version(k),()=>setVersion(k))
 r.clips.forEach(([bv,sec,cap],j)=>{
  const b=option('times',j,'',()=>clip(j,true));b.title=bv+'　'+time(sec)+'　'+cap
  el('span',b,time(sec));b.append(cap);b.dataset.sec=sec
 })
 current=best(r);angle=first(r,current)
 clip(Math.max(0,r.clips.findIndex(c=>c[1]===t)),load)
}
function move(dir){
 const index=groups.findIndex(q=>q.id===(r.id===6?8:r.id))
 show(groups[(index+dir+groups.length)%groups.length].id)
}
$('next').onclick=()=>move(1);$('prev').onclick=()=>move(-1)
document.addEventListener('keydown',e=>{
 if(e.ctrlKey||e.altKey||e.metaKey)return
 if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();move(e.key==='ArrowLeft'?-1:1)}
})
function openHash(){const [id,t]=location.hash.slice(1).split('@').map(Number);show(id,t)}
window.addEventListener('hashchange',openHash);openHash()
</script></body></html>"""


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, nargs='?', default=Path('final'))
    parser.add_argument('framing', type=Path, nargs='?')
    args = parser.parse_args()

    def source(p):
        if not p:
            return None
        folder = p if p.exists() else HERE / p
        return (folder if folder.suffix == '.json' else folder / 'summary.json').resolve()

    build(source(args.source), OUT, source(args.framing))
