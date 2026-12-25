# 逐潮 · 云海白鳐的 DevKit 实测

本次在单独的 TestMapArea 单机 PIE 中使用原版模板锤和默认放置碰撞。加速的是世界时钟，倍率为 8，施工和套皮的间隔与批量均未改动。测试后恢复时钟及主题默认值，退出专用编辑器，清理挂载副本并核对地图文件哈希。没有写入正式游戏。相册及数据位于本机 `outputs/方舟工坊实测/工坊原创/白鳐-DevKit建造对照`。

## 读入和施工

原稿经 PrimalStructureTemplate 的字符串导入保留 1,982 件，直接读取原始 WhiteRay.template 和统一主题压缩文件都只保留 1,693 件。289 个缺失编号与原点相对坐标中 |X| 或 |Y| 大于 4,500 cm 的编号完全相同。左右翼各 84 件，尾段 121 件。此处只记录该模板的实测边界。

| 独立试验 | 放下 / 提交 | 复查 |
| --- | ---: | --- |
| run1 | 28 / 1,693 | 地基建成，1,480 件无吸附点，185 件无地面或吸附点 |
| west、east、jetty | 28 / 1,223、23 / 1,205、22 / 963 | 各用空场景，存在重叠，不能相加。双翼各 320 件在对应分区均无吸附点 |
| lower | 88 / 1,693 | 仅下移三排底墙和门框 10 cm |
| deck | 185 / 1,693 | 将 Z 大于零的构件下移 10 cm。8 件要求附近地基支撑 |
| base185 | 185 / 185 | 取 deck 实际建成的部分单独测试，完工套皮通过 |
| scale、aligned | 20 / 25、25 / 25 | 重新布置的试件。只将 5 块天花板偏航角从 0° 改为 180° 后完工套皮通过 |

停工原因来自停工时对保留模板的逐件复查，无法还原每次尝试的所有中间状态。第一排 20 个连接点在 120 至 240 cm 范围内每 5 cm 扫描一次，只有 200 cm 处命中吸附。改动后的实建结果另列在上表。deck 需要附近地基的原稿编号从 1 开始，分别为 211、212、1438、1508、1720、1722、1798、1800。

## 统一主题与缩放

本机 ArchitectAtelier 的主题 7301 临时增加 41 个选项，复用 7 个提供方的模型，保留 BSE 原始参数。测试中将原本关闭的 AllowSkinScale 打开，范围由 0.5 至 2 调为 0.1 至 5。没有将改动写回模组。原版锤的两个完工试验都只选择一次模板皮肤、确认一次。实际模型、位置、朝向、变体和 6 槽配色通过核对，包括 12 处缩放。全栋未触发完工菜单。

完整外观只在另开的空场景按原位直接摆放。UpdateVariant 后 1,236 个参数保留但模型均为 1 倍。随后调用主题蓝图 GetSkinScale 和 ScaleSkin，1,236 处均符合工坊模型尺寸，其中双翼 380 处。材质、曝光和阴影仍有差异。相册按相同相对视点、目标点和水平视角拍摄，保留了各自画幅。

排除自身后用 CheckNotEncroaching 检查已摆好全栋时的阻挡，184 件有风险。实例和类默认对象结果相同，上移 4,100 cm 的对照全部通过。临时去掉外观缩放再恢复，184 个编号完全一致。双翼有 4 件，逐次排除邻居时，737 需排除 1377 与 1381，739 需排除 1377，1057 需排除 1447 与 1451，1059 需排除 1447。这些是完整布局中的几何风险，实际施工先卡在吸附。单独排除邻居仅用于查询。

## 本地复测

需要原工程及工坊相册、本机皮肤目录和相应已安装资源、ArchitectAtelier、DevKit 5.8 以及工坊的私有测试连接。以下命令在仓库根目录运行。每次用新会话名。准备工作和实验依赖同一版白鳐原稿。

```powershell
python -B -X utf8 work/devkit/manta_theme.py
python -B -X utf8 work/devkit/manta_sections.py
python -B -X utf8 tools/manta_bse.py --prepare
python -B -X utf8 work/devkit/manta_lab.py start ray2
python -B -X utf8 work/devkit/manta_lab.py status ray2
```

编辑器就绪后，以下动作均通过 `python -B -X utf8 work/devkit/manta_lab.py 动作 ray2` 单独执行。

1. 首次用 mount、play，等玩家就绪再 init。随后 build ray2 run1。每次 build 的结果写到 `work/output/manta-pie/ray2/计划名`。等待 progress.json 的 done 为真，查看 scene.json，部分完工时运行 probe。run1 还需 sweep 与 shoot。摄影是异步操作，等待该次 native/progress.json 的 status 为 done。
2. 每组实验结束执行 restore、stop。下一组用 play、install 代替首次初始化。依次执行 west、east、jetty、lower、deck、base185、scale、aligned。scale 使用 `build ray2 scale --method menu`。base185 与 aligned 也执行 shoot。仅在场景空白时开始下一组。
3. 单独 play、install 后执行 control，等待 visual/progress.json 完成。再执行 refresh、detail，各自等待 scaled/progress.json 完成，最后执行 collision。全程没有向模板锤场景填充缺件。
4. 执行 restore、stop、shutdown，待编辑器进程退出后 cleanup。以下操作离线执行。发布器会重新核对原稿、现场、相机及截图，输出固定的本机相册及 ZIP。再次生成前保留需要的旧版。

```powershell
$sessionDir = 'work/output/manta-pie/ray2'
foreach ($plan in 'run1','base185','aligned') {
    python -B -X utf8 tools/manta_bse.py "$sessionDir/$plan/native/audit.json" --job "$sessionDir/$plan/job.json"
}
python -B -X utf8 tools/manta_bse.py "$sessionDir/visual/audit.json" "$sessionDir/scaled/audit.json"
python -B -X utf8 tools/manta_release.py --session ray2
```
