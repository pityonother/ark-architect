from pathlib import Path
from html import escape
import base64,json
root=Path(__file__).resolve().parent
out=root.parent/'outputs'
results=json.loads((root/'results.json').read_bytes())
def uri(f):return 'data:image/'+f.suffix[1:]+';base64,'+base64.b64encode(f.read_bytes()).decode()
def img(f,label):
 return f'<figure><figcaption>{escape(label)}</figcaption><button title="点击放大" class="photo"><img src="{uri(f)}" alt="{escape(label)}"></button></figure>'
notes={
'405':('海岸木屋与温室','正面山墙、三联台阶、门廊和右侧窗带都能辨认。265 个皮肤件均映射到 Frontier 或 FrontierGlass 网格。预览里地基底座完全露出，原图中地基有一部分埋在沙地里。本机 Frontier 图集提供了木纹与瓦片细节。实拍门廊下方更暗，地形、染色和局部灯光仍有差异。'),
'2054':('山坡双层住宅','对照两处尖顶、阳台、左右入口和侧面走廊，主体关系相符。原图有木板和夜景灯光，文件实际记录的是石制结构，390 件均未记录皮肤。编辑器保留石制外观和外露支柱，不凭照片补造装饰与地形。'),
'1459':('星形交易中心','圆锥屋面、环形平台、星形侧翼和入口台阶可以对应。1,609 件带皮肤，未还原第三方外观的发光条和表面细节。下部尖角及屋檐保留了原版结构的接缝。两个入口对位索引 277、278 原样导出。'),
'452':('GTP HQ 3.0 主体','中央玻璃尖顶、外围斜墙和向下收尖的屋顶轮廓可以对应。1,904 件使用未匹配的皮肤，按基础泰克和温室构件显示，ClearGlass 用泰克玻璃参数近似。原图中的大门装饰、地面布置和部分细节不同。作者同时提供了另一份 12 块地基模板，并注明部分位置需要手动处理。'),
'12':('独立下沉地板','这是 GTP HQ 的第二个文件，只有 12 块泰克地基。对照坐标能确认 3 列、4 行、标高 40。公开页面没有单独对应的独立完工截图，因此这里只展示编辑器渲染。'),
'starter':('新生成的试建样本','3×3 泰克玻璃屋使用 9 块地基、11 面泰克墙、1 个短门框、1 扇短门、12 面温室墙和 9 块天花板。首块地基作为起点，其余 42 件逐个从已有构件的吸附候选中产生。无模组皮肤。尚未进入游戏试建。')}
page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>方舟建筑工坊 · 实拍对照与验证</title>
<style>
*{box-sizing:border-box}html{background:#101b25;color:#e4eef6;font:15px/1.72 "Segoe UI","Microsoft YaHei",sans-serif}body{margin:auto;padding:32px clamp(16px,4vw,80px) 72px;max-width:1740px}a{color:#77e2d2;text-decoration:none}a:hover{text-decoration:underline}
header,nav,.sub,.stats{display:flex;gap:18px;align-items:center;flex-wrap:wrap}header{justify-content:space-between;border-bottom:1px solid #374954;padding-bottom:16px}header b{font:600 18px 'Segoe UI',sans-serif}header span,em{font-style:normal;color:#70e0cf}nav a{padding:6px 11px;background:#203440;border-radius:5px}
h1{font-size:clamp(24px,3vw,40px);margin:28px 0 8px}p{color:#bed0dd;margin:8px 0 18px;max-width:1100px}.sub{color:#a3becb;font-size:13px;margin-bottom:12px}h2{margin:0 0 4px;font-size:23px}article{padding:28px 0;border-top:1px solid #324959}section{display:grid;grid-template-columns:1fr 1fr;gap:16px}figure{margin:0;min-width:0}figcaption{color:#a6c4d3;font-size:13px;padding:6px 0}img{display:block;width:100%}button{display:block;border:0;padding:0;background:none;cursor:zoom-in;width:100%}figure img{border-radius:8px;background:#14212b}.stats{padding:10px 0;color:#a9c5d2;font-size:14px}.stats b{color:#e4eef6;font-variant-numeric:tabular-nums}summary{color:#ffcb86;cursor:pointer}details{margin-top:12px}.side{padding:10px 14px}.side img{border-radius:8px}dialog{width:96vw;max-width:1880px;background:#101b25;padding:6px;border:0;border-radius:10px}dialog::backdrop{background:#030b15dd}dialog img{cursor:zoom-out;max-height:91vh;object-fit:contain}table{border-collapse:collapse;width:100%;font-size:14px;white-space:nowrap}td,th{padding:9px;border-bottom:1px solid #2d404e;text-align:right}th{color:#9cc2d0;font-weight:500;background:#182b39}td:first-child,th:first-child{text-align:left}.tbl{overflow:auto;margin-bottom:20px}strong{color:#ddecf4}footer{color:#93aebd;font-size:13px}
@media(max-width:840px){section{grid-template-columns:1fr}.side{padding:0}.stats{gap:8px 14px}}@media print{article{break-inside:avoid}nav{display:none}}
</style><header id="top"><b>ARK <span>Architect</span>　方舟建筑工坊</b><a href="ARK-Architect.html">打开离线编辑器 ↗</a></header>
<h1>从模板锤数据还原建筑</h1><p>五份 Wikily 模板合计 <em>4,296 件</em>，全部找到本机 DevKit 的对应基础网格。在编辑器打开后直接下载，五份 JSON 均与源文件逐字节一致。四张游戏实拍由原作者发布，左图取自本机编辑器的实际渲染。点击任一图片可放大。</p>
<div class="tbl"><table><thead><tr><th>样本</th><th>建筑件</th><th>结构类</th><th>位置及角度吻合</th><th>仅位置吻合</th><th>未匹配位置</th><th>JSON 原样导出</th></tr></thead><tbody>"""
for k in list(notes)[:5]:
 a=results[k]
 page+=f'<tr><td><a href="#s{k}">{notes[k][0]}</a></td><td>{a["pieces"]:,}</td><td>{a["classes"]}</td><td>{a["exact"]:,}</td><td>{a["angle"]}</td><td>{a["none"]}</td><td>一致</td></tr>'
page+="""<tr><td>全部 · 结构类去重</td><td>4,296</td><td>97</td><td>4,276</td><td>13</td><td>7</td><td>5 / 5</td></tr></tbody></table></div>
<p><strong>如何读表</strong>　按双方吸附点距构件原点的最大半径筛选邻件，再枚举本地算法允许的候选。位置误差不超过 1 UE 单位、三轴角度各相差小于 0.25° 记为吻合。结果表示能找到一个解释当前摆放的邻件。它不能衡量画面相似度，也不能证明支撑、地形、跨层碰撞或游戏施工顺序可行。</p>
<p><strong>本机独立样本</strong>　19 份 .template 共 3,956 件。其中一份与上表的 GTP HQ 主体相同。按文件内容及结构类、坐标、朝向与翻转标记去重后，18 份独立模板有 <em>1,940 / 1,969</em> 件位置和朝向吻合，28 件未匹配，1 件为目录外的模组传送器。统计使用本机文件，报告不包含私人模板原文。</p>
<p>相机角度按入口和屋顶手工对齐，未做图像配准。对照时主要看结构轮廓、相对位置和比例。这些画面用 DevKit 的纹理和模型在本地渲染，此组对照未开启地形，动态照明与模组皮肤也有差异。<a href="#evidence">查看规则与数据来源 ↓</a>　<a href="Construction-Review.html">查看 39 份施工复核</a>　<a href="Terrain-Review.html">创世纪 1 · PvE 地表选址与下沉地板</a></p>"""
page+='<article id="court"><h2>棱光庭院　·　同一份模板的两种光照</h2><div class="sub"><a href="Tek-Courtyard.json" download>下载 351 件模板锤 JSON ↓</a>工坊原创　/　11 × 7 格　/　15 种构件</div><section>'+img(root/'output/playwright/court-day.png','编辑器 · 日光')+img(root/'output/playwright/court-night.png','编辑器 · 夜景')+'</section>'
page+='<p>以上均为离线编辑器截图。左翼是通高玻璃中庭，中间的阶梯连接悬挑露台。模型保留独立的玻璃与窗框材质槽。门上的六边形纹理取自 T_HexPack_mask，日间青色与夜间暖色取自 TekDoor_BASEMIC。按 L 可调整曝光、泰克发光和玻璃浓度，调整不会写入模板。</p><p>除首块地基外，350 件均找到前面已放置的构件作为吸附候选。玻璃山墙还按网格中心做了额外对齐检查。当前预览没有进入游戏，不能据此确认支撑和碰撞一定通过。</p></article>'
for k,(name,desc) in notes.items():
 a=results[k];pid=452 if k=='12' else k
 link=(f'<a href="https://wikily.gg/zh-cn/ark-survival-ascended/building-templates/templates/{pid}" target="_blank" rel="noopener">Wikily #{pid} · 原作 ↗</a>' if k!='starter' else '<a href="Tek-Glasshouse-3x3.json" download>下载 43 件试建 JSON ↓</a>')
 page+=f'<article id="s{k}"><h2>{name}</h2><div class="sub">{link}<span>{escape(a["author"])}　·　{escape(a["name"])}</span></div><section>'+img(root/f'output/playwright/render-{k}.png','编辑器 · 实际渲染')
 if k not in ('12','starter'):
  page+=img(root/(k+'.avif'),'Wikily · 作者游戏实拍')
 else:
  page+='<div class="side"><h2>验证范围</h2><p>'+desc+'</p></div>'
 page+='</section><div class="stats">'+''.join(f'<span>{title}　<b>{value}</b></span>' for title,value in [('构件',a["pieces"]),('基础模型匹配',f'{a["mesh"]} / {a["pieces"]}'),('已匹配皮肤网格',f'{a["skinModels"]} / {a["skin"]}' if a["skin"] else '无皮肤数据'),('位置及角度吻合',a["exact"])])+'</div>'
 if k not in ('12','starter'):page+='<p>'+desc+'</p>'
 if a['inspect']:
  page+='<details><summary>查看 '+str(len(a['inspect']))+' 件需复核的记录</summary><p>构件编号从 0 开始，可在编辑器的「检查」页定位。未匹配也可能来自自由放置或搜索范围限制。</p>'
  for i in a['inspect']:
   page+=f'<div>#{i["index"]}　{escape(i["name"])}　'+('角度待核对' if i['state']=='angle' else '未找到匹配位置')+'</div>'
  page+='</details>'
 page+='</article>'
page+="""<article id="evidence"><h2>材质、吸附和放置规则的来源</h2>
<p><strong>材质实例</strong>　380 条网格材质路径中，379 条接入本机贴图或材质参数。另有一条引擎占位材质 WorldGridMaterial，使用素模。五份网站模板实际显示的网格均有材质映射。这里统计可用的原版或已匹配皮肤网格，不把没有资源的第三方皮肤计为还原。</p>
<p>从 DevKit 读取 950 份源贴图，另读取两份天空贴图。木材、石制和 Frontier 使用图集与法线，泰克采用实际分色区、CCOT 遮罩、表面法线及材质颜色。温室玻璃 MI_Greenhouse_Glass 的粗糙度为 0.05，不透明度上下限均为 0.5。MI_Tek_Glass 的不透明度上下限均为 0.7。网页采用视角相关透明度、预过滤环境反射及近似泛光。曝光、光源、反射、透光、发光增益和降面细节不等同于游戏画面。</p>
<p><strong>数据校验</strong>　抽取两个目录内的 1,158 份 Texture2D，全部通过通道最小值与最大值和 DevKit 元数据的比对。这项检查与预览实际用到的贴图数量分别统计。贴图降采样后使用 WebP，保留两套 UV 的模型有 444 条记录。</p>
<p><strong>原生函数</strong>　通过本机编辑器模块与调试符号只读核对 GetSnapToLocation、AllowSnapByTypeFlags 和 AllowSnapByClassAndTags。放置件与目标的主匹配组须有位交集。放置件的非零附加组必须在对应轴匹配。类与标签分别做包含和排除检查。97 种样本构件两两组合，9,409 个方向组合中，79 组少了共 1,885 个候选，样本几何命中数没有下降。</p>
<p><strong>放置条件</strong>　从 867 个蓝图类默认对象读取 70 种有明确值的放置字段。在单件属性中展开「蓝图字段与来源」可查父类覆盖。接地、柱支撑、墙面、水下和同位判断仅作离线提示。引擎 IsAllowedToBuild 还会查询实际碰撞、地形、地基链和运行时蓝图。未执行这些动态检查，未测试游戏自动建造。选点方式另参考 <a href="https://devkit.studiowildcard.com/guides/snapping-updates">Wildcard 吸附说明</a>，材质分区参见 <a href="https://devkit.studiowildcard.com/guides/colorization">官方染色指南</a>。</p>
<p>DevKit 101.4.350.866339 目录提供 728 个结构类、713 份可用结构模型映射、22 个 Frontier 系列皮肤组合和 3,911 条静态吸附记录。基础模型与皮肤模型均按组件相对变换转换，部分设备为骨骼网格静止姿势。单件翻面用局部 X 镜像近似。</p>
<p>对这批样本实际使用的 98 种网格与变换组合，逐面比较原始和减面后的轴对齐包围盒。每种组合取六面绝对偏差的最大值，中位数为 0 厘米，95 分位为 2.595 厘米，最大值为 6.041 厘米。该数值只反映减面对外边界的影响。</p>
<p>导出保留原始染色、皮肤和未知扩展字段。分区染色、通电变化与动态附加部件使用简化预览。施工批次由本机静态规则和接地假设推演。<a href="Construction-Review.html">查看施工复核</a>　<a href="Placement-Evidence.md">查看吸附规则和复测记录</a></p>
<a href="#top">返回顶部 ↑</a></article><footer>本机离线对照资料。示例及图像归各自作者所有，原作链接见每一节。</footer>
<dialog><img alt="放大对照"></dialog><script>const d=document.querySelector('dialog');for(let b of document.querySelectorAll('.photo'))b.onclick=()=>{d.querySelector('img').src=b.querySelector('img').src;d.showModal()};d.onclick=()=>d.close()</script></html>"""
(out/'Comparison.html').write_text(page,'utf-8')
