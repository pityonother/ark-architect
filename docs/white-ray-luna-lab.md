# 霁月版复测与打包

依赖[栈桥版的本机环境](white-ray-dock-lab.md)、本机皮肤目录、原版四锤通过记录 `work/output/manta-pie/rayDock1/full2/source.json` 及对应的 V2 工坊。数据和临时统一主题留在本地。工具从原四段分别追加，检查全部旧记录后再合并。不要把本机试验用的统一主题二进制文件当作普通游戏模板。

## 生成和建造

以下命令在仓库根目录执行。使用新会话，之前的完成记录不需要删除。打包目标和工坊拍摄目录应为空。已有 `gallery` 时先保留其副本，另存本次结果。

```powershell
node tools/ray_luna.mjs
python -B -X utf8 work/devkit/luna_run.py theme
python -B -X utf8 work/devkit/luna_run.py stage
$session='rayLunaNext'
$lab="work/output/manta-pie/$session"
$pub="work/output/ray-luna/gallery"
function Invoke-LunaStudio($op){python -B -X utf8 work/devkit/manta_lab.py $op $session}
function Invoke-LunaTrial($op){python -B -X utf8 work/devkit/luna_run.py $op $session @args}
Invoke-LunaStudio start
```

1. 等引擎初始化完毕。用 `Invoke-LunaStudio status` 确认专用实例，依次运行 `Invoke-LunaStudio mount`、`Invoke-LunaStudio play` 和 `Invoke-LunaTrial install`。
2. 执行 `Invoke-LunaTrial build fit2 hub+left+right+tail`。等 `$lab/fit2/progress.json` 变为 complete 且 done 为真，检查 `scene.json`。保留默认菜单路径。
3. 运行下方工坊采集命令，完成后执行 `Invoke-LunaTrial verify`。再依次运行 `Invoke-LunaTrial photo`、`Invoke-LunaTrial moon`、`Invoke-LunaTrial detail`。每次等待对应的 `native`、`moon` 或 `detail` 子目录中 `progress.json` 返回 done 且 restored 为真，再执行下一项。

```powershell
python -B -X utf8 tools/ray_dock_publish.py "$lab/fit2/source.json" --angles work/output/ray-luna/angles.json --out $pub --size 1920x1046 --verify-edit --luna
```

## 对照和回收

执行 `Invoke-LunaStudio restore`、`Invoke-LunaStudio stop`、`Invoke-LunaStudio play`。在新空场中直接运行 `Invoke-LunaTrial build bare hub+left+right+tail stock`。等待 bare 目录显示完成，再运行 `Invoke-LunaTrial reference`。确认 `bare/native/progress.json` 显示拍摄和恢复完成。依次执行 restore、stop、shutdown，等专用实例退出后再执行 `Invoke-LunaStudio cleanup` 核对地图和清理临时挂载副本。

```powershell
python -B -X utf8 tools/ray_luna_delivery.py $pub "$lab/fit2" "$lab/bare" 'outputs/方舟工坊实测/工坊原创/逐潮·云海白鳐-霁月版复测'
```

打包器重新核对四段原始记录、实建后的组件变换与取景参数，检查统一主题逐件还原、双组位置、朝向和染色，再回读两个压缩档。对原模组组只记录皮肤差异，正式服兼容性需单独测试。
