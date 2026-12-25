# 白鳐 · 左翼悬挑实验

先看画册第 2 张正面和第 5 张翼腹，再切到第 11 张单墩、第 19 张三墩。打开本机交付目录的 `index.html`，按 1–4 切换日景、夜景、工坊与昼夜对照，左右方向键换机位，F 全屏。共 26 个机位、52 幅 DevKit 实拍和 26 幅同机位工坊预览。夜景使用临时月夜环境，未加摄影点光。背景、照明和相机均不写进建筑模板。

## 结果

在本机 ARK DevKit 5.8.3 单机 TestMapArea 内，三组各自从空场开始。默认建筑碰撞，原版 `WeapBaseClipboardAndHammer_C`，实验时钟加速。各启动自动建造一次，完工时各选择一次模板皮肤并确认一次。三组都没有补件或事后移动建筑。

| 工程 | 实建 | 左翼落地支撑 | 左翼小装饰箱 | 其中带 BSE | 工坊可编辑件 |
| --- | ---: | --- | ---: | ---: | ---: |
| join 主厅合建 | 417 / 417 | 新增 0 处 | 52 | 30 | 685 |
| arc 独立翼座 | 61 / 61 | 1 处 | 52 | 30 | 329 |
| sail 现成变体试样 | 93 / 93 | 3 处 | 54 | 54 | 93 |

**翼面不能当作露台。** 角色移动组件使用半径 45 cm、半高 86 cm 的胶囊，从初稿 120 块白瓷上翼板各自中心上方做 380 cm 地面检测。合建和单墩各 0/120 处获得可行走结果，各 3/3 块翼根真实顶板通过对照。两轮新增的 320 个可见翼面组件均无碰撞并忽略玩家通道。翼下的斜杆也属于外观。主厅自身的地基和立柱依旧存在。

## 曲面怎样建成

1. 三墩先采用现成的长帘、桥毯等皮肤变体，沿真实的斜面与顶板铺开。模板锤可以建齐，但正面有折角，布褶也很明显。
2. 独立翼座只建一座地基、五节柱和三块顶板。左翼改用本机 Dollhouse Deluxe 的方板、三角板和两种柱形模型。把初稿同模型、同染色的构件沿翼展排序，每组最多七个，共做成 52 个小装饰箱变体。对每个模型逆算相对装饰箱的位移、转角和尺寸，补偿 BSE 对位移和尺寸的共同缩放。先前 143 箱试样有 43 箱未建成，不能据此认定游戏存在固定的 100 箱上限。
3. 合建时沿用霁月版主厅源稿 365 件，在已有的三块顶板上放 52 箱。沿横轴从该排顶板中心线到最远翼尖饰件原点约 55.09 米，按每格 300 cm 计为 18.36 格。延伸的是皮肤模型，装饰箱本体都在主厅。主厅原有模型与染色保留，因统一主题重排，247 件的 VRT 编号有变化。合建共 175 个装饰箱，153 件带 BSE。
4. 初稿对照取自之前的 DevKit 摆拍数据。单墩与合建的模板锤实建分别对照 320 个可见组件，逐个比较资产、位置、方向、缩放和六个染色槽，两组均通过 320/320。合建最大位置差小于 0.000002 cm。此值描述三维变换。渲染仍受材质、阴影和环境光影响。

## 怎样使用交付文件

- `WhiteRay-Fin-join.arkwork`、`WhiteRay-Fin-arc.arkwork` 和 `WhiteRay-Fin-sail.arkwork` 是工坊分件稿。前两份把 52 箱展开为原来的 320 件，便于逐片查看和编辑。编辑后需要重新分组并生成主题，直接导出分件稿不会得到本轮施工数据。
- `仅DevKit实验` 中保留每次实建的二进制模板、主题配方和输入记录。`layout.json` 对应组合皮肤中的箱号和初稿零基编号。每个模板需要同目录那一版临时主题 7301 与本机模组。未打包第三方模型和材质，也没有给正式游戏安装这个主题。单独复制模板到游戏无法复现组合皮肤。
- `实测/summary.json` 汇总各试验。`scene.json` 是模板锤过程，`native/audit.json` 是实建读回，`fin-compare.csv` 是网格明细，`floor.json` 与 `player-collision.json` 是角色地面和碰撞读数。三墩对照另附 `grades.csv`。
- 本轮仅验证左翼与主厅一起从空场建造。未测试追加到已完工建筑、镜像双翼、原翼舱通行、存档重载、联网复制和远距离剔除。霁月完整版独立保留。

## 本机复测

需要原项目的 DevKit 实验环境和已安装的皮肤资源，以及 `work/output/manta`、`manta-pie/ray1/scaled` 与 `manta-pie/rayLuna1/fit2` 等已有数据。生成命令会更新实验中间目录，复测前单独备份，保留旧拍摄和验证记录。以下以合建为例。

```powershell
node tools/fin_sail.mjs
$session='rayFinNext'
python -B -X utf8 work/devkit/fin_run.py prepare $session join
python -B -X utf8 work/devkit/manta_lab.py start $session
```

用 `manta_lab.py status` 确认就绪后依次用同一会话执行 `mount` 和 `play`。等玩家就绪后按顺序执行下列命令。其余两组分别改用 arc 和 sail，在新的空场上进行。

```powershell
python -B -X utf8 work/devkit/fin_run.py install $session join
python -B -X utf8 work/devkit/fin_run.py build $session join join1
# 等待 join1/progress.json 完工，再开始拍摄
python -B -X utf8 work/devkit/fin_run.py photo $session join
# 等待 native/progress.json 完成且已恢复环境。三墩组跳过地面采样
python -B -X utf8 work/devkit/manta_lab.py pie $session work/devkit/fin_floor.py
python -B -X utf8 tools/fin_compare.py "work/output/manta-pie/$session/join1" --joined
```

PowerShell 管道使用 UTF-8。单墩比对去掉 `--joined`，三墩使用 `tools/ray_dock_check.py`。每组结束后用 `manta_lab.py` 依次执行 `restore` 和 `stop`。全部结束执行 `shutdown`，等该实例退出再执行 `cleanup`。用 `tools/fin_publish.py` 分别生成三组工坊对照到空目录。最后运行 `tools/fin_deliver.py`，依次传入新交付目录和合建、单墩、三墩的实测目录。
