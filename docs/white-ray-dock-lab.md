# 栈桥版的复测与打包

沿用[白鳐原稿实测](white-ray-devkit.md)的本机资产、全量工坊、初版主题及实验连接。生成前保留上次产物。构件始终位于本地。四锤的落点均相对首锤，后段用第一个新地基作为锚件。每次只在本工具拥有的空白 TestMapArea 中运行。

## 准备四段

在仓库根目录运行。先有原稿的 `work/output/manta/manta.json`、`work/output/manta-pie/theme.json` 和 `plan.json`。下列命令写入独立的 `work/output/ray-dock` 目录，使用同一批已安装的资源和 43 个可选外观，包含新增的白色大理石斜板与屋顶。

```powershell
node tools/ray_bridge.mjs
python -B -X utf8 work/devkit/ray_run.py theme
$session='dockNext'
function Invoke-RayStudio($task){python -B -X utf8 work/devkit/manta_lab.py $task $session}
function Invoke-RayDock($task){python -B -X utf8 work/devkit/ray_run.py $task $session @args}
Invoke-RayStudio start
```

## 单机试验

1. 选择没有用过的会话名。等待启动日志的引擎初始化完成，执行 `Invoke-RayStudio status` 确认，再依次执行 `Invoke-RayStudio mount`、`Invoke-RayStudio play` 并等待玩家就绪。
2. 原模组试验执行 `Invoke-RayDock build stock1 hub+left+right+tail stock`。程序让引擎生成原生文件，再让原版锤读回，使用随建随套。该轮没有扩展统一主题。
3. 观察 `work/output/manta-pie/<会话>/<试验>/progress.json`，仅在 done 为真且 phase 为 complete 时运行 `Invoke-RayDock photo`。等本轮 `native/progress.json` 的 status 为 done，再依次执行 `Invoke-RayStudio restore`、`Invoke-RayStudio stop`。
4. 重新 `Invoke-RayStudio play`，就绪后依次执行 `Invoke-RayDock install`、`Invoke-RayDock build full2 hub+left+right+tail`。本轮使用完工菜单，每段仅选一次模板皮肤。重复第 3 步。
5. 最后 `Invoke-RayStudio shutdown`，等本次进程完全退出，再 `Invoke-RayStudio cleanup` 核验地图并清理临时挂载。留存原地图与所有原模板。具体中间实验的目录名可自行指定，保持正式两组输入相同。

## 工坊回读和核验

```powershell
$base="work/output/manta-pie/$session"
$preview="work/output/ray-preview/$session"
python -B -X utf8 tools/ray_dock_publish.py "$base/full2/source.json" --out $preview --verify-edit
python -B -X utf8 tools/ray_dock_delivery.py $preview "$base/stock1" "$base/full2" "outputs/方舟工坊实测/工坊原创/栈桥版-$session"
```

发布脚本对本版的总件数、两种外观处理方式、实际模型、位置、各段启动次数、对位、截图机位及文件回读逐一断言。若更新资产或改变布局后不再重现，请先检查差异。正式包用原模组试验的引擎文件，按 JSON 数据核对独立的工坊编码与回读。两种压缩器的字节流可能不同。
