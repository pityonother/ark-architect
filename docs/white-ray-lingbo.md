# 逐潮 · 云海白鳐 | 凌波

凌波版把第一版的弧形双翼和玫瑰尾桥接回霁月主厅。西侧是观星卧房，东侧是临海茶室。穿过两间房的中央通道，沿翼下长廊向前，两端露台伸出了翼檐。夜里可以沿玫瑰花拱入厅，从青色的前缘光带辨认朝海的方向。

## 欣赏与编辑

双击交付目录的 `index.html`。有 39 个机位可选，按 1–5 切换实建日景、夜景、工坊、昼夜对照和工坊与实建对照。拖动对照图上的分界，左右键换机位，上下键换章节，F 全屏。压缩包请完整解压后再打开画册。

建议先看「白鳐 · 凌波」「海上双弦」「一笔长尾」，再看「向海长廊」「浪尖看海」「第一道月门」和「星图与月椅」。日夜各 39 张实拍，另有 39 张工坊预览。8 个机位提供关闭摄影点光及室内补光的夜景原图。拍摄使用临时海蓝背景与模拟日月光。常规画册额外使用 48 盏摄影点光及部分室内柔光，这些灯光、背景和相机均不写入模板。

在本机方舟建筑工坊 V2 打开 `WhiteRay-Lingbo.arkwork`。这个外观稿中有 1,723 个可编辑单元，组合变体已逐件展开。开档、显示、选件编辑和撤销已经检查。通过 `实测/工坊与实建编号.csv` 可以查到对应的实际宿主与初稿编号。外观稿中的分件更改需要重新编排到组合变体，直接导出分件稿无法生成下方两份施工数据。

## 在什么条件下建成

在本机 ARK DevKit 5.8.3 单机 TestMapArea 空场运行。采用默认建筑碰撞、原版模板锤和本机会话统一主题 7301。时钟加速 8 倍用于缩短等待。最终两锤各启动一次自动建造，完工各选择一次模板皮肤并确认一次，均未补建或重启。

| 顺序 | 实建 | 施工条件 |
| --- | ---: | --- |
| 01 海冠双翼 | 739 / 739 | 主厅、两室、双翼、翼根观景廊、端台。瞄准并确定模板原点后，开工前站到前庭外，避开西墙下方的地基。 |
| 02 曲桥迎宾 | 130 / 130 | 后方首块地基吸附主厅末端，第二锤原点相对首锤为 (0, −5100, 0) cm，偏航 0°。实测偏差 0 cm。 |

共 869 件，包含 340 个装饰箱、304 件带 BSE 缩放的构件。拍完后再次比对场中实体，869 件全在。两锤由空间范围和可靠吸附点决定。首轮试验中角色挡住过西廊地基，最终试验在落锤定位后、启动自动施工前，先将测试角色移到第一锤原点的相对位置 (0, 2190, 115) cm。

**两份二进制模板只用于 DevKit 试验。** 组合变体通过现有本机皮肤资源在临时统一主题内注册。`仅DevKit实验` 保存了原版模板锤实建所用的两份文件与配方，不包含第三方模型或已发布的 Mod。单独拷贝模板到正式游戏无法还原组合皮肤。未测试正式服、多人同步、存档重载或远距离剔除。临时注册和拍摄环境已经撤销，测试地图未改动。

## 复核记录

- 霁月主厅 365 件，加上卧房和茶室原有 56 件陈设，逐件核对了实建位置、外观模型、尺寸、方向、材质槽和染色。保留双层玻璃，向观景廊的一侧各开一处中央通道。
- 初稿左翼 320、右翼 320、听潮尾廊 170、栈桥 34，全部纳入实建。832 个模型沿用原位置。每侧 6 根金色装饰撑杆下移 128 cm，避开新廊道。844 个模型均通过对应位置、方向、缩放和六个染色槽复核。外侧翼面只作观赏，原支撑斜肋也属于外观。翼根房间、观景台、尾桥使用实际承重结构。
- 30 个组合外观宿主显示 200 个新增装饰模型，包括青金边线、发光鳞纹、翼尖和桥下灯饰。模型亮度与照明、曝光和场景有关。
- 从迎宾梯下段至迎宾台、沿曲桥进厅、绕过厅柱进入两室与两条观景廊，六条路线按最长 30 cm 间隔采样。实际角色移动组件和玩家碰撞胶囊测得 927/927 个落脚点可站立，921/921 段之间无阻挡。此项验证地面与净空，未用玩家手动走完全程，未覆盖每块装饰面。
- `实测/summary.json` 汇总结果，`scene.json` 记录施工，`tide-compare.csv` 逐件记录几何比较，`walk-report.json`、`link-report.json`、`steps-report.json` 记录六条路线。霁月完整版与单翼实验各自保留。

## 开发复测

需要本机工坊、皮肤索引、第一版及霁月版原始记录和原有临时主题环境。复测前保留已有中间数据和交付目录，使用新会话、试验名与交付目录。下列命令从仓库根目录运行。先生成蓝图数据和机位，再启动专用 DevKit。

```powershell
$session='rayTideNext'
$trial='fit'
$folder="work/output/manta-pie/$session/$trial"
function Invoke-TideLab($op) { python -B -X utf8 work/devkit/manta_lab.py $op $session @args }
function Invoke-TideRun($op) { python -B -X utf8 work/devkit/tide_run.py $op $session @args }
python -B -X utf8 work/devkit/tide_run.py prepare
python -B -X utf8 tools/tide_views.py
Invoke-TideLab start
```

等初始化完毕再执行 status、mount、play。确认本机会话准备好后按顺序建造。拍摄之间需要分别等待 `native/progress.json` 和 `moon/progress.json` 中的 status 为 done 且 restored 为真。

```powershell
Invoke-TideLab status
Invoke-TideLab mount
Invoke-TideLab play
Invoke-TideRun install
Invoke-TideRun build $trial
# 等待试验目录中的 progress.json 报告完成
Invoke-TideLab pie work/devkit/tide_walk.py
Invoke-TideLab pie work/devkit/tide_access.py
Invoke-TideRun photo native angles
# 确认第一组拍摄结束后再继续
Invoke-TideRun photo moon moon
# 确认月夜对照结束，再复查实体
Invoke-TideLab pie work/devkit/tide_stability.py
Invoke-TideLab restore
Invoke-TideLab stop
Invoke-TideLab shutdown
# 等专用进程退出
Invoke-TideLab cleanup
python -B -X utf8 tools/tide_compare.py $folder
python -B -X utf8 tools/tide_audit.py $folder
python -B -X utf8 tools/tide_publish.py $folder
python -B -X utf8 tools/tide_delivery.py $folder "outputs/方舟工坊实测/工坊原创/凌波复测-$session"
```
