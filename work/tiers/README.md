# 方舟建筑工坊 · 多材质预览

用桌面版 Edge 或 Chrome 打开 `outputs/Lookout-Materials/Preview.html`。已打开旧版时请重新载入。进入 Steampunk-212.html 可直接查看 Epic Steampunk Starter House。

## 快速使用

1. 在「示例库」内搜索作品名、作者或编号，也可勾选「混合材质」。每张卡片显示可换件、温室、其他保留件和总件数。可换件按具备多级同型构件的类型统计，具体目标能否替换，以选定材质后的清单为准。
2. 混搭模板自动选择覆盖可换件最多的等级。覆盖相同优先用原搭配已有的较高等级。已经同级的构件无需替换。只含一个等级的模板保留原搭配作对照，并提供另一个等级的预览。切换茅草、木制、黏土、石制、金属、泰克时，每一份方案都从换材前的建筑重新计算。
3. 「原搭配」展示作者的基础构件。「对照」可拖动中线，「换材后」展示整栋目标方案。按住空格临时回看。原作配图仍是作者提供的游戏画面。
4. 温室不参与升级或降级，也不会把其他建筑改成温室。温室整条记录逐字段保留，包括作者附加的外观数据。预览只显示构件的基础模型。其余构件恢复基础外观，保留原有染色、变体、位置、旋转、翻面与对位关系。预览保留作者编号，施工版可调整导出顺序。作者原文件在主工坊「示例库 → 保存原件」与独立原件压缩包中。
5. 点开保留项查看未替换的构件。未识别类、特殊变体、设施、锁定件以及缺少匹配的构件保留原类型。部分门窗要在同一框体上核实换材前后的吸附位置和角度。目标不支持现有翻面时保留原件。
6. 可用「范围」或「选择构件类型」只修改一部分。点击统一材质按钮恢复整栋方案。「看全套」显示同一相机和光照下的可用方案。用「导出原搭配」另存换材前的基础版，「打包全套」包含一份基础版和有变化的方案。
7. 点击「施工复核」对照静态相交、放置检测、支撑与自动建造顺序。点击构件对旁的「定位」隔离两件，「交换先后」切换待放件与已建件，「查看整栋」返回上下文。青色为已建碰撞体，黄绿色为待放检测盒，橙色为与碰撞体相交的检测盒。检测盒相交仍可能被类型规则过滤。
8. 主工坊打开混搭示例和导入模板锤时也会自动统一，撤销一次可恢复原搭配。保存的工程、分段包和撤销记录保留手动搭配。主工坊可单独导入工程并保存分组和场地。未进行游戏内验证。

## 默认施工版

从「施工版」或 Construction-Library.html 进入。示例库中的每份作者文件都有茅草、木制、黏土、石制、金属、泰克六个输出。默认显示已调整的版本，输入 #编号可查看相应原作的全部材质。点击下载即可保存当前方案。主工坊示例库右侧也可选择材质，点击「编辑此版」或下载。

整份调序会输出 Ordered.json。分段后装会输出 Stages.zip，解压后按相同落点和方向依次使用 01-base.json 和 02-part.json。两个文件互不重复，alignment.json 是重组索引。Ground 表示只在底柱接地假设下触发，Residual 表示仍有新增放置命中，Split 表示超长原件按容量拆分。版本在导出时直接生效，不改变屏幕中的构件编号。

编辑器以整份换材副本的内容摘要匹配施工方案。变更坐标、删除构件、局部选择、锁定底图等操作不会沿用失配的排序。温室原始字段保持不变。静态相交与放置命中分别记录，常规结果合并预排序和文件顺序两种推演。接地假设独立统计。全库数据只覆盖已有模型和本机规则，未在游戏中测试。

## 示例

- #212 的 607 件可换建筑含木制 358 件、茅草 226 件、石制 23 件。默认统一为石制，替换 584 件。8 个蓄水池保留。泰克和金属方案均可切换 607 件。换材后可在工具里查看新增相交的位置。
- #161 的 963 件石制建筑可在六种等级间预览，原有 166 件温室保留全部原始字段。完整方案提供本机离线吸附、支撑和施工推演对照。
- 打开 Roof-270.html 可检查金属屋顶。Roof-Comparison.html 可拖动滑杆对照修复前后渲染。深度精度修正只作用于三维视口。

## 施工复核与录屏

主工坊的「换材质」窗口也有「复核换材后的施工兼容性」。这里对比当前工程与待应用方案。打开混搭作品后如需和作者原搭配对比，可先撤销一次自动统一，或直接使用多材质预览。检查不会自动改动当前模板。超过 2,000 件建议分段，支撑推演最多 5,000 件，新增相交一次最多细查 1,500 对。未知、截断或不完整项目会提示。

蒸汽朋克小屋可直接打开 Steampunk-212-Metal-Check.html 或 Steampunk-212-TEK-Check.html。查看 Steampunk-212/Construction-212.md 可了解逐项结果。金属版默认文件仍是完整 615 件。只有选择分步方案才会下载 614 件主体，完成后需手动补放原 #336 栏杆。不要把两份叠加导入。

本机另有 ARK-Recorder.html 录屏台。用 Edge 或 Chrome 打开，选择工坊标签页并共享，结束时点击「停止共享」或「停止并保存」。保持录屏台打开至下载完成。默认静音，桌面和麦克风都无需授权。仅在选择标签页时可隔离桌面内容。

## 本机复核

沿用项目的依赖、本机 DevKit 提取物与 Wikily 的本地缓存，不需要重复请求站点。在 work 目录依次运行。

```powershell
node --test tiers/base.test.mjs
node tiers/library.mjs
node tiers/study.mjs
python -B tiers/devkit_check.py
node tiers/witnesses.mjs
node --test tiers/*.test.mjs
node tiers/fleet_run.mjs
node tiers/fleet_pairs.mjs
node tiers/fleet_witnesses.mjs
node tiers/search_fleet.mjs
node tiers/refine.mjs
node tiers/optimize.mjs
node tiers/chains.mjs
node tiers/balance.mjs
node tiers/minimize.mjs
node tiers/stress.mjs
node tiers/verify_order.mjs
node tiers/compile_fleet.mjs
node tiers/publish_fleet.mjs
node tiers/stress_final.mjs
python -B tiers/pack_fleet.py
node tiers/build.cjs
python -B wikily/render.py --unified
node build.cjs
python -B wikily/verify.py
python -B tiers/unified.py
python -B tiers/check_mixed.py
python -B tiers/check_construction.py
python -B tiers/check_fleet.py
python -B tiers/verify.py
python -B tiers/roundtrip.py
python -B tiers/export.py --full
python -B deliver.py --material-source
```

新建缓存时先生成不含示例库的工坊作为渲染入口。可用 ARK_SKIP_LIBRARY=1、ARK_MATERIAL_SHELL=1、ARK_HTML=output/playwright/base-build/shell.html 执行 node build.cjs，再用 python -B wikily/render.py --unified --shell。生产用 node build.cjs 前清除这三个临时变量。

library.mjs 遍历每个去重文件和每个等级。unified.py 按源文件逐件比较并回读压缩包。verify.py 和 check_mixed.py 复核浏览器显示、实际下载与重新导入。study.mjs 复核 #161 的结构检查。完整程序需要本机 DevKit 提取结果和 Wikily 缓存。

本地原件与配图来自 [Wikily 的作品页面](https://wikily.gg/zh-cn/ark-survival-ascended/building-templates/templates/161)，保留原作者信息供本机对照。
