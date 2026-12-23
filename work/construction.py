from pathlib import Path
import json,base64
here=Path(__file__).resolve().parent
out=here.parent/'outputs'
data=json.loads((here/'order/study.json').read_bytes())
groups=[data[k]['total'] for k in ('wikily','local','devkit')]
public=data['wikily']['list']
names=['Wikily · 5 份','本机去重 · 18 份','DevKit 自带 · 16 份']
parts=['#1459　星形交易中心','#2054　山坡双层住宅','#405　海岸木屋','#452　GTP HQ 主体','#452　下沉地板']
def shot(n):
 return 'data:image/png;base64,'+base64.b64encode((here/'output/playwright'/(n+'.png')).read_bytes()).decode()
page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>方舟建筑工坊 · 施工核对</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#0c151e;color:#ebf2f7;font:15px/1.76 'Segoe UI','Microsoft YaHei UI',sans-serif}
main,header{max-width:1190px;padding:0 36px;margin:auto}header,.flex{display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap}header{height:86px;border-bottom:1px solid #2b3a46}header b{letter-spacing:1.5px}
a,em{color:#6be5cd;text-decoration:none;font-style:normal}a:hover{text-decoration:underline}nav{display:flex;gap:18px;flex-wrap:wrap}h1,h2,h3{line-height:1.4;letter-spacing:.02em}h1{font-size:clamp(27px,4vw,43px);margin:6px 0 12px}
h2{font-size:24px;margin:10px 0 14px}p{color:#afc2d0;margin:8px 0 14px;max-width:76ch}
section{padding:35px 0;border-bottom:1px solid #2b3a46}small{letter-spacing:1.7px;color:#7ad8cd;font-size:12px}
.tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-top:23px}.tiles div{padding:13px 20px;border:1px solid #29404c;background:#13232e;color:#a4bac9;border-radius:9px;font-size:13px}
.tiles strong{display:block;font:600 28px/1.4 Consolas,monospace;color:#f1fcff}.tiles div:last-child strong,.warm{color:#ffc880}
button,select{border-radius:6px;border:1px solid #304658;background:#132531;color:#d0dfeb;font:inherit;padding:5px 14px;cursor:pointer}button[aria-pressed=true]{background:#13393a;border-color:#387f79;color:#80f4dc}
button:hover,select:hover{border-color:#6be5cd}#tabs{display:flex;gap:7px;margin-bottom:14px;flex-wrap:wrap}
figure{margin:0}figure[hidden]{display:none}figure img{width:100%;display:block;border:1px solid #28404f;border-radius:8px;cursor:zoom-in}figcaption{margin-top:10px;color:#bfceda;font-size:14px}
.scroller{overflow:auto}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}th,td{text-align:right;border-bottom:1px solid #243747;padding:11px 10px;white-space:nowrap}th:first-child,td:first-child{text-align:left}th{font-weight:400;font-size:13px;color:#a5bccb}td:nth-child(4){color:#7ae4d2}
.note{padding:14px 18px;background:#182937;border-left:3px solid #f1bc75;margin:20px 0;color:#cad8e1}
.cards{display:grid;grid-template-columns:repeat(2,1fr);gap:23px}.cards h3{font-size:17px;margin:18px 0 0}
details{padding:14px 0;border-bottom:1px solid #26394b}summary{cursor:pointer;color:#75e2ce}footer{font-size:13px;color:#829aad;padding:28px 0 50px}
dialog{background:#0b131a;max-width:98vw;max-height:99vh;padding:5px;border:0}dialog::backdrop{background:#050a11da}dialog img{display:block;max-width:94vw;max-height:94vh;cursor:zoom-out}
@media(max-width:760px){header,main{padding:0 15px}header{height:auto;padding-block:16px}.tiles{grid-template-columns:repeat(2,1fr)}.cards{grid-template-columns:1fr;gap:4px}section{padding:23px 0}}
</style>
<header><b>ARK <em>Architect</em>　/　建筑工坊</b><nav><a href="Terrain-Review.html">地表选址</a><a href="Comparison.html">实拍对照</a><a href="Courtyard-Construction.csv" download>庭院施工清单</a><a href="ARK-Architect.html">打开编辑器 ↗</a></nav></header><main>
<section><small>ASA DEVKIT　/　101.4.350.866339</small>
<h1>同一栋建筑，换个接地条件会怎样？</h1>
<p>使用 39 份已有模板，分别检查吸附姿态、支撑、碰撞体与施工候选顺序。下方可切换接地假设，查看哪些建筑依赖柱脚支撑。数据来自本机静态分析与离线编辑器，未运行游戏。</p>
<div class="tiles"><div><strong>18,085</strong>样本构件</div><div><strong>17,900</strong>位置与三轴角度吻合</div><div><strong>18,084</strong>有碰撞形体或探针</div><div><strong>342 + 300</strong>静态重叠与可能相交对数</div></div>
</section>
<section><small>01　/　施工推演</small><div class="flex"><h2>比较施工条件</h2><select id="mode" aria-label="推演条件"><option value="scheduled">不预设柱脚接地</option><option value="assumingBottomGround">每列底柱接地</option><option value="assumingPillarGround">全部支撑柱接地</option><option value="avoidOverlap">不预设接地并暂缓静态重叠</option></select></div>
<p id="desc"></p>
<div class="scroller"><table><thead><tr><th>样本</th><th>构件</th><th>姿态吻合</th><th>可排入</th><th>待核</th><th>重叠 / 可能相交</th></tr></thead><tbody id="summary"></tbody></table></div>
<div class="note" id="explain"></div><h3>Wikily 分项</h3><div class="scroller"><table><thead><tr><th>模板</th><th>构件</th><th>姿态吻合</th><th>可排入</th><th>待核</th><th>重叠 / 可能相交</th></tr></thead><tbody id="examples"></tbody></table></div>
<p>本机 19 份样本中剔除与 GTP 主体重复的一份。DevKit 自带 11 份默认模板和 5 份精选模板。上表按三组相加，未将同一作者的不同设计合并。姿态吻合要求位置误差不超过 1 厘米，每轴角差小于 0.25°。可排入代表模型在当前假设下找到一条施工路径，不代表游戏通过率。</p>
</section>
<section><small>02　/　编辑器实测</small><h2>从批次找到具体构件</h2><div id="tabs"></div>"""
shots=[('plan','施工回放','原创「棱光庭院」第 52 批，青色为本批候选。351 件在默认假设下全部排入 71 批，13 件被跳过后重新排入。43 件小屋可排入 9 批。两份示例都没有剩余碰撞提示。'),('chain','支撑路径','点击屋顶构件 #275 并显示链路。黄色折线连接屋顶、墙体与地基。它是静态吸附关系的几何证明，游戏实际使用的父件可能不同。'),('intersect','碰撞线框','Wikily #405 的小天花板嵌入整板。青色与橙色标出两个实际碰撞体，作者可能有意这样摆放。线框不代表游戏一定拒绝。'),('palettes','染色与皮肤','选择全部可编辑构件，第 5 区选择钴蓝色。127 个染料 ID 源自本机 MasterDyeList，分区开放情况按对应构件筛选。'),('cobalt','玻璃试色','347 件写入了第 5 区。玻璃使用固定洋红遮罩，第 5 区还会影响部分泰克发光。框架采用自身材质的分区贴图，最终明暗和透光是浏览器近似表现。')]
for i,(f,h,t) in enumerate(shots):
 page+=f'<figure data-tab="{h}" {"hidden" if i else ""}><img alt="{h}" src="{shot(f)}"><figcaption>{t}</figcaption></figure>'
page+="""</section><section><small>03　/　定位差异</small><h2>底柱接地后仍有五件需要复核</h2><p>在编辑器右侧打开施工，切换柱脚条件，输入原构件编号即可定位。下列编号从 0 开始。原建筑已存在，模板不包含玩家放置时使用的临时支撑与施工历史。</p>
<div class="cards"><div><h3><a href="https://wikily.gg/zh-cn/ark-survival-ascended/building-templates/templates/405">#405 · 海岸木屋</a></h3><p>三段扁木柱 #128、#166、#205 能互相对位。两端与其他建筑只找到反向链接，三件互相等待，缺少可确认的第一件。</p></div><div><h3><a href="https://wikily.gg/zh-cn/ark-survival-ascended/building-templates/templates/452">#452 · GTP HQ 主体</a></h3><p>细扁泰克柱 #735 与 #1000 的反向候选分别是 #655、#700 和 #897、#951。现有吸附点不能从这些邻件直接推出两根柱的当前位置。</p></div></div>
</section><section><small>04　/　证据边界</small><h2>从本机查到了什么</h2>
<details open><summary>支撑与柱脚</summary><p>GetNearbyFoundation 检查同一连接链上的候选基础，比较水平距离是否严格小于构件上限和基础加成之和。默认上限 950 厘米，蓝图中还见 1,110 与 1,550。条件柱直接吸到独立地基时可获得支撑标记，柱上叠柱不自动继承。此页按模板本身推演，未指定地图落点。<a href="Terrain-Review.html">创世纪 1 实际地表与对位复核 ↗</a></p></details>
<details><summary>碰撞体与放置限制</summary><p>在 728 类中读取 551 类专用碰撞组件、156 类主网格简化碰撞、15 类放置探针，另有 6 类未知。通过分离轴检测和吸附接缝过滤，定位静态交集。模板锤进入 IsAllowedToBuild 后还可能调用 CheckNotEncroaching，实际判定取决于世界碰撞、吸附点例外、服务器配置及蓝图回调。</p></details>
<details><summary>模板排序与施工扫描</summary><p>ConvertToTemplate 和 GetTemplateUploadData 会先处理地基与栅栏地基。向下取整高度后按首个相差小于 75 厘米的组归类，各组按代表高度升序，组内按 X＋Y 交替正反。GetAutoBuildBatch 从头扫描，跳过已建、禁用与当前不合格项。默认每批最多 5 件，TryBuildEntry 再次检查。模板中没有实机施工日志，实际批次、同分先后和失败时的行为都不能由保存文件单独证实。</p></details>
<details><summary>真实贴图与上色</summary><p>模型库共 713 个基础模型，另有 22 种已核对皮肤组合。950 张源贴图与两张天空贴图参与预览。核对 7 套主材质图与 230 个有分区贴图的材质实例。对导入预设保留完整参数，未安装模组、动态通电或特殊皮肤可能只显示原版外观。</p></details>
</section><footer>离线验证记录　/　<a href="Placement-Evidence.md">本机函数、字段与复现步骤</a>　·　<a href="Tek-Courtyard.json" download>庭院 JSON</a>　·　<a href="Tek-Glasshouse-3x3.json" download>小屋 JSON</a></footer></main><dialog><img alt="放大对照"></dialog>
<script>const records=__STATS__
const el=id=>document.getElementById(id),num=n=>n.toLocaleString('en-US')
function render(){
 const k=el('mode').value
 const row=([label,x])=>'<tr><td>'+label+'</td>'+[x.entries,x.exact,x[k],x.entries-x[k]].map(n=>'<td>'+num(n)+'</td>').join('')+'<td>'+x.overlap+' / '+x.possible+'</td></tr>'
 el('summary').innerHTML=records.groups.map(row).join('')
 el('examples').innerHTML=records.parts.map(row).join('')
 el('desc').textContent='所有情景都先假定独立地基可落地且材料充足。'+({scheduled:'默认只将具有直接地基证据的柱作为新支撑。',assumingBottomGround:'将每条连续竖直柱列的底段视为接地，上部柱段仍需验证连接。',assumingPillarGround:'所有可作支撑的条件柱都当作已找到地面。这是一项宽松假设。',avoidOverlap:'先建件与后放件出现已识别静态重叠时暂缓后放件，也可能暂缓依赖它的构件。'})[k]
 const house=records.parts[1][1]
 el('explain').textContent='山坡住宅在本情景可排入 '+house[k]+' / 390 件。模板有 98 根条件柱，缺少独立地基。仅假设 33 根底柱接地，推演就能从 0 件变为 390 件。游戏实际地形仍待确认。'
}
el('mode').onchange=render;render()
const figs=[...document.querySelectorAll('figure')],dialog=document.querySelector('dialog')
const tabs=figs.map((f,i)=>{
 const b=document.createElement('button');b.textContent=f.dataset.tab;b.setAttribute('aria-pressed',String(i===0))
 b.onclick=()=>figs.forEach((g,j)=>{g.hidden=j!==i;tabs[j].setAttribute('aria-pressed',String(i===j))})
 el('tabs').append(b);f.querySelector('img').onclick=e=>{dialog.querySelector('img').src=e.target.src;dialog.showModal()};return b
})
dialog.onclick=()=>dialog.close()
</script></html>""".replace('__STATS__',json.dumps({'groups':list(zip(names,groups)),'parts':list(zip(parts,public))},ensure_ascii=False))
(out/'Construction-Review.html').write_text(page,'utf8')
