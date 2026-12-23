# ARK Architect 方舟建筑工坊

## 2.0 桌面版

参见 [桌面版快速入门](../docs/desktop.md)、[皮肤与装饰箱](../docs/skin-studio.md) 和 [本机数据恢复](../docs/versions.md)。主编辑器按 K 打开本机皮肤库。

开发需要 Windows x64、.NET 10 SDK、WebView2、Node 24、Python 3.12 或以上、Chrome、Edge 和本机数据。先在 work 运行 `npm.cmd ci` 和 `python -m pip install -r requirements-desktop.txt`，随后回到仓库根目录。构建脚本会锁定还原 NuGet 依赖。默认只生成候选版本，添加 `--install` 才会切换正式程序。

```powershell
python -B tools/desktop_build.py --verify-v1
python -B tools/verify_desktop.py work/output/desktop/publish --v1 outputs/ARK-Architect.html
$env:ARK_V2_EXE=(Resolve-Path 'work/output/desktop/publish/ARK Architect.exe').Path
python -B work/desktop/integration.py
$env:ARK_RUN_DESKTOP='1'
Set-Location work
python -B test_ui.py
```

手头只有 V2 资源时用 `--from-library <索引与资源包所在目录>`，跳过 V1 对照和原始素材打包。测试入口为独立工作目录，默认运行程序不会开启调试端口。桌面版和离线单页共用视口、模板锤解析、换材、地形和施工规则。重建 V2 无需运行单页构建入口。

### 重跑桌面版验证

在仓库根目录使用已安装的正式程序和保留的 V1.0.1 单页。性能测试以新进程交替启动，避免与缩略图全量检查、游戏或其他图形工作同时运行。报告工具只在本机复制画面和两份示例展示页，运行前要完成集成测试。

```powershell
$env:ARK_V2_EXE=(Resolve-Path 'outputs/ARK-Architect-V2/ARK Architect.exe').Path
python -B tools/verify_desktop.py outputs/ARK-Architect-V2 --v1 outputs/ARK-Architect.html --save work/output/desktop/resource-validation.json
python -B work/desktop/integration.py
python -B work/desktop/resilience.py
python -B work/desktop/benchmark.py --trials 5
python -B tools/desktop_review.py
python -B work/desktop/review_test.py
```

性能数据见本机 `outputs/V2-Review/对照报告.html`。视口对比取第一轮截图。首帧在加载层撤去两个动画帧后记录。内存按隔离进程树统计，程序自身和渲染进程分别呈现。大资源的读取量只统计桌面资源包，不含启动时校验的 SQLite 索引。

## 旧版单页

这份代码配合本机 Windows 版 ASA DevKit 101.4.350.866339 使用。日常直接用 Edge 或 Chrome 打开交付的 ARK-Architect.html。文件包含本机模型的简化预览、原始 UV 和部分网格的第二套 UV、材质实例参数、压缩贴图、构件库、吸附记录、示例和参考图。无需安装服务，编辑、草稿和导出均在本地进行。模型缓存与参考图用于本机对照。

## 六材质施工版

主工坊的示例库右侧可按材质下载默认施工版，或点击「编辑此版」。选择换材后，只有内容与已计算的完整版本一致才会应用已验证的排序。工程与屏幕中的编号保持不变，整份调序只修改导出副本。分段版的两个模板需按相同原点和朝向依次使用。版本包包含原件对位关系，温室完整保留。点击「保存原件」仍可取回最初的下载文件。未进行游戏测试。

## 混搭模板换材

主工坊和多材质预览共用同型构件规则。载入时统一为基础建筑，保留六区染色、形态、坐标、旋转、翻面和对位点。原有温室保留完整原始记录，也不作为换材目标。混搭模板优先选择能覆盖最多可换件的等级，覆盖相同时优先原有材质中较高的一种。主工坊打开混合示例或导入原始模板锤后，撤销一步可恢复原搭配。工程和分段包保留用户主动设计的混搭。

示例库的「保存原件」和 Wikily-Templates.zip 保留作者的原始数据。Wikily-Unified.zip 为基础外观、统一等级的独立副本。使用说明和检查步骤见 tiers/README.md。

## 快速检查自己选的位置

1. 打开 ARK-Architect.html，导入模板或用「地形 → GTP HQ 3.0 → 打开组合工程」。从 Terrain-Review.html 可以直接进入 GTP 的地形检查。项目未替换前可关闭窗口。
2. 在右侧「地形 → 选址」选创世纪 1 分区，载入地形，点小地图再点位置，按「检查这个位置」。滚轮可放大。也可在「输入坐标 / 朝向」填写世界 X、Y、Z（厘米）和偏航角。游戏经纬度为估算。地图点选自动建议 Z，坐标输入允许沿用填写高度。再次导入普通模板锤可勾选沿用落点。工程和分段包用自身场地。
3. 结果卡直接显示地形支持、当前高度不支持、原结构不支持或待核原因。点击「定位 #编号」看该构件和地面剖面。若只差高度，推荐整栋升降。若需架空，点「查看原地改法」预览等高换板、实际柱段和清障变化。确认才改，X、Y、偏航不动。Ctrl+Z 可撤销。未知地表、区域限制与固定障碍须另行判断。
4. 点击「疑似杂物」查看方位、距离和关联构件。橙色是优先核查项，只有外框相交、固定景物、可能承地的实例和仅显示网格分别列出。模型名称提示物体类型，不能证明现场仍在或一定能采集。点「存检查单」保存一份文字说明，含原位置、建议、构件编号、相关杂物。建议应用后会重新检查。
5. 「底部」可看分件剖面、轮廓、柱脚和检测 CSV。「施工」查看支撑链、批次和待核件。地形通过只说明相应地面条件。关掉地形后，施工检查沿用原来的无场地假设。「更多工具」中保留自动选址、邻域微调、容差、支撑和底座设置，普通选点不会触发换址。
6. 自由地形模拟器支持平地、缓坡、阶地、丘陵、沟谷、断崖、手绘和水面。地图与笔触只保存到 .arkwork。分段面板可叠加模板、选基准点、移动和旋转整组、查看阶段、导出和重新导入 ZIP。ZIP 中编号开头的 JSON 是模板锤文件，对位说明和 alignment.json 留在工坊。
7. GTP 双模板从 Wikily #452 的 1,987 件主体与 12 块地板组成。默认下沉 60 cm 是可调假设。下沉组受底座生成器保护。建议用 .arkwork 保存落点、分组和保护信息。工坊也能按原始编号、位置和朝向识别此次组合副本的 JSON。经过其他工具重排的 JSON 请先确认分组。

## Wikily 示例库

双击同目录的 Wikily.html 可进入独立试阅草稿。普通编辑器也能点左上「示例库」。公开目录共 1,908 个作品，其中 1,904 个可以编辑。打开原件、对照效果、查看文件编号及重建方法见 [wikily/README.md](wikily/README.md)。此版本是离线快照。

## 第一次打开

1. 首次打开是 351 件的「棱光庭院」，已有草稿时会优先恢复。按 L 可切换 DevKit 材质或素模，选择展厅、日光、夜景，调整曝光、泰克发光、玻璃浓度。这些选项仅影响预览，不保存为游戏设置。左上角点击建筑名称，从示例库切换。点击右侧的游戏截图，或视口右侧的双图按钮，并排对照实拍。Tab 收起两侧面板。
2. 按 C 给每一块上不同的颜色。悬停查看编号。单击选择，Shift 加选或拖框。框选按可见层内的构件中心计算，可能包含被遮挡件。选中后可看结构类、消耗物品、数字坐标、角度、模板数据和吸附点。编号从 0 开始。
3. 左键拖动环绕，右键拖动平移，滚轮缩放。F 聚焦所选。左下选吸附、网格和自由放置，设置步长和放置水平面。1 格为 300 UE 单位。右下按原点高度剖切，隐藏不影响全量导出。
4. 选「新建」从空地开始，或者选「建房」生成一个可继续编辑的矩形房间。快速建房可选择 1–20 格宽、1–20 格深、1–6 墙高，以及木、石、金属或泰克。大跨度平顶可能需补柱。
5. 点击构件卡片进入连续放置。方舟吸附模式下指向目标构件，Q / E 循环候选。R 在候选中优先匹配朝向，在空地直接改变角度。红色表示当前候选无法放置。黄色表示条件待查或山墙偏心，仍可用于规划。开启地表后，方舟吸附模式下常规地基和底柱按地表取高。网格模式可指定高度。Esc 返回选择。
6. 在属性中输入坐标或角度。多选时数字代表相对增量。M 启用移动，单击新位置。方向键和 PageUp / PageDown 按步长平移。R 旋转，Ctrl+D 复制，Delete 删除，Ctrl+Z / Y 撤销重做。使用「阵列」快速铺设地基，选中后可作镜像、环形复制或整组换材质。镜像尝试切换左右结构，楼梯、门和皮肤请复核。
7. 单件属性可展开「蓝图字段与来源」和「材质槽与贴图」。前者显示生效字段和声明该值的父类，后者列出预览用的材质实例、父材质和贴图名。部分源材质含有同名的上限、下限参数，界面按原字段记录显示。「清单」可按实际结构或备料物品归类并下载 CSV。「检查」可以运行静态邻件吸附与放置条件复核。点击异常项聚焦。支撑路径、静态碰撞体和推演批次用于找出需要复核的位置。地表预检的结论会随落点更新，动态碰撞、服务器配置和特殊模组逻辑仍需游戏判定。
8. 导入支持游戏导出的 JSON、剪贴板文本、已验证的 v1 .template 子集和 .arkwork 工程。可以选择本机 ShooterGame/Saved/StructureTemplates 下的文件。二进制仅读，遇到尚未验证的扩展会拒绝导入。无选区时可选择叠加另一模板，按原坐标加入工程。
9. 存工程保留锁定状态、建筑和示例引用。编辑器还会尽力把最近一个工程保存到浏览器本地。重要设计请用 Ctrl+S 单独存工程，浏览器更换、文件移动、清理缓存或空间不足可能导致草稿不可用。
10. 「导出模板锤」可复制 JSON 或下载 JSON。默认不含锁定底图，也可选「全部」或「仅选中」。每份限制为 2,000 件，超过时可转到「地形 → 分段」，按分组或推演批次导出 ZIP。原坐标保留，snapOverrides 按零基索引重排，删除的目标引用会清除。分批对位和排除底图后的游戏支撑需单独确认。
11. 等方便测试时，打开 Tek-Glasshouse-3x3.json 或用默认「建房」，复制模板锤数据。在 PC 游戏模板锤中先 Import，选 Local 放置全息模板，再按条件使用 Auto Build。不要把 JSON 改名为 .template 覆盖存档。当前没有进行游戏实测。

## 施工、碰撞和上色

- 点击检查并运行整栋复核。点击碰撞对可聚焦，在青色与橙色的碰撞体之间检查交叠。单件属性支持显示到地基的链路，路径编号可以逐个点击。接缝过滤后剩余的重叠也可能来自有意搭接。
- 施工页自动计算候选顺序。拖动进度、逐批前后查看或播放。原构件编号从 0 起，候选序号与批次从 1 起。底图视为已建。柱脚默认不预设接地，可选每列底柱或全部支撑柱。暂缓静态重叠选项模拟更保守的处理，打开后一些后续构件也可能暂缓。
- CSV 是带原件索引和依赖关系的施工核对表。导出模板锤仍生成原格式 JSON，不会把推演数据写入游戏模板。预演期间全量导出仍包含后续批次。工程发生修改后需重算。
- 选择未锁定的单件或多件，打开「六区染色」。先选区域，再选染料，应用后检查场景。第 5 区可改变玻璃与泰克发光，实际可用分区由基础建筑决定。
- 详见 order/evidence.md、support/evidence.md、collision/evidence.md 和 paint/README.md。源模板没有记录实际建造日志，离线批次和可排入件数用于对照假设。

## 可验证范围

- 模型与贴图从本机 DevKit 只读生成。本版有 728 个结构类，713 个可用基础模型，15 个以占位体呈现。五种巨型门框按蓝图复用并镜像右侧门柱。部分设施只显示静止主组件。使用构件自身的模型和材质。
- 实际网格引用 380 种材质路径，接入了其中 379 种，余下的是 Cannon_SM 的 WorldGridMaterial 占位槽。另读取一份泰克玻璃实例做近似。950 份建筑源贴图和两张天空经过压缩、分通道采样或降采样。上色根据默认材质、区域遮罩和模板染料近似混合，不能还原所有玩家涂装、通电效果和第三方着色器。日光和夜景使用本机天空盘，地面和展厅环境近似生成。支持浮点帧缓冲的浏览器在夜景下有泛光。
- 网格采集脚本在 mesh，源纹理解码在 texture，材质继承和离线混合逻辑在 materials，视口材质和光照逻辑在 src/surface.js。泰克分色遵循本机 MM_StructureKit_Tek 的六个参数说明，依次为红、绿、蓝、青、品红、黄。温室玻璃使用独立槽，视角相关的透光量、法线强度、反射、金属度和发光增益根据网页渲染调节，不能当作原生 UE 材质图输出。
- 放置来源、核对的原生函数与验证范围见 snap/evidence.md。单件条件复核包括位置占用、需要吸附、墙面、建筑地面、地基支撑距离、接地和水域等条件，部分仅作提醒。未执行原生碰撞检测和蓝图回调。几何吻合不代表自动建造通过。
- 查看 Comparison.html 可并排比较游戏截图与编辑器渲染。Tek-Courtyard.json 是 11×7 的展示别墅，Tek-Glasshouse-3x3.json 是 43 件小屋。两者均可导入后逐件修改。未进行游戏内建造。

## 开发与构建

早期本机源码压缩包随附五份模板 JSON 和四张参考图。私有 Git 仓库只存源码和说明，构建前请恢复相应版本的本机构建输入。预览二进制可从本机已有 DevKit 重建。使用 Node.js 24 和 Python 3.13，Python 需要 numpy、Pillow（带 WebP 支持）、scipy、shapely 2、pefile 和 capstone，浏览器测试另需 playwright 和本机 Chrome / Edge。解压后在 work 目录运行，先安装当前目录及 mesh 子目录中锁定的依赖。包内默认路径为 C 盘 ADK101。

```powershell
npm.cmd ci --prefix .
npm.cmd ci --prefix ./mesh
python snap/catalog.py
python mesh/mesh_cache.py
python mesh/validate_meshes.py
python -B texture/validate.py
python -B collision/extract.py
python -B paint/generate.py
python -B materials/bake.py
python -B paint/verify_masks.py
python -B materials/check.py
node snap/showcase.mjs
python -B terrain/world.py
python -B terrain/extract.py --cached-list
python -B terrain/verify.py
python -B terrain/context.py
python -B terrain/atlas.py
python -B terrain/proof.py
python -B terrain/static_world.py
python -B terrain/scenery.py
python -B terrain/scenery.py --pack
python -B terrain/foliage.py
python -B terrain/clearing.py
node terrain/study.mjs
node terrain/examples.mjs
# 第一次准备皮肤库用下一行。已有完整本机目录时可以直接执行 node build.cjs
python -B skins/rebuild.py --browser-test --install
node --test terrain/terrain.test.mjs
node --test exchange/exchange.test.js exchange/native.test.js order/order.test.mjs collision/collision.test.mjs paint/paint.test.mjs support/tests.mjs
node order/study.mjs
node snap/test.mjs
node snap/check-audit.mjs
node snap/room.test.mjs
node --test snap/diagnostics.test.mjs snap/gable.test.mjs
node snap/compare-solve.mjs
node snap/holdout.mjs
node results.mjs
python test_ui.py
python test_planning.py
python test_materials.py
python showcase_ui.py
python audit_ui.py
python report.py
python test_report.py
node order/export-demo.mjs
python construction.py
python -B test_terrain.py
python -B test_site.py
python -B terrain_report.py
python -B deliver.py
python -B test_construction.py
python -B test_terrain_report.py
```

地表证据与脚本入口见 terrain/evidence.md。地形源、临时索引、场景缓存和原生模块未打包。重建时保留本机 DevKit 101.4 及其匹配符号，使用全新的缓存目录。只读网页不需要安装开发依赖。

如 DevKit 在其他目录，catalog.py 接受 --root 指向 Projects/ShooterGame/Content，mesh_cache.py 的 --kit 指向 DevKit 安装根，materials 脚本通过环境变量 ARK_CONTENT 接受完整 Content 路径。texture/validate.py 和 native 下的可选核对脚本使用本机默认安装位置。mesh_cache.py 使用该安装目录已有的解压库，读取未烹饪的模型与组件变换。mesh/validate_meshes.py 接受安装根路径作为第一个参数。新 DevKit 的资产结构、变量和放置规则可能改变，请复核网格覆盖、视图和样本后再更新。

要核对本机版本的放置函数，native 目录附了独立的只读定位脚本。此步骤可选，不参与网页构建或运行。使用 Windows 内置 DbgHelp 读取对应编辑器模块的 PDB。check.py 另需 Python 的 pefile 和 capstone。先执行 `python native/symbols.py` 生成本地索引，再执行 `python native/check.py 'GetSnapToLocation*' 'IsAllowedToBuild*'` 可查看这些函数对已识别放置函数的直接调用。没有符号或版本变更时不得套用旧偏移。归档中不包含原生模块、符号文件和本机的私人模板。

Web 项目在 src，构建为单文件 HTML，包含依赖的许可证说明。使用 Three.js 与 OrbitControls、Lucide、fflate。吸附提取和求解模块在 snap，模板交换层在 exchange。示例库使用 Wikily 公开建筑目录，原有 405、2054、1459、452 等精选入口仍在。参考图由原作者发布，工坊模型预览单独标注。脚本不会启动游戏或改写游戏目录。
