# 长情改造版的 DevKit 实景摄影

本地命令适用于 Windows 上的 ARK DevKit 5.8、ArchitectAtelier 已配置的 TestMapArea 和工坊改造库。源模板、本机已安装的模组、用户素材、PIE 日志和截图均不随代码分发。模型、材质和蓝图仍由各自的模组提供。

## 成片如何理解

按模板的相对坐标、方向和翻转生成 PrimalStructure。为了完整拍摄树屋、悬空结构和台座，场景采用 AlwaysSpawn，未执行原版模板锤的选址、碰撞、支撑、消耗或联机权限检查。场景在单机 PIE 中逐栋建立，只保存实景截图和核对文件。

1. 先对齐编号 06 和 08 的中文 BOSS 台，沿 Z 移动 −487.5 cm。按构件、位置、姿态、外观和变体核对重叠项。保留 08 的顺序、精度、93 个新增构件及中轴 BSE。英文 07 独立保留。
2. 读取本机外观索引、模型、材质覆盖和装饰箱参数。在内存中为统一主题追加 402 个选项，不持久修改皮肤默认值。绑定主题后写入持久化参数，再调用 UpdateVariant 和染色更新。部分精灵高墙需要在变体 RootLoc 使用单面墙的 −150 cm 偏移，因为四个挂点会重新指定 MeshLoc。
3. 实体和镜头集中在测试区内。实测靠近地图边界时，组件仍能查出可见网格，所属实体却可能被引擎隐藏。逐镜检查截图前后每个实体的隐藏状态，剖视图按模板原点的相对高度精确筛选。普通遮挡、透明度和粒子最终效果仍需看图。
4. 逐件核对皮肤、变体、染区和模型，另按组件的局部变换复核 BSE 和接缝。对动态材质名、空槽和工坊翻转差异分别报告。相同材质名不能证明全部动态参数一致。

## 本地复跑

需要已生成的 changqing 和 changqing-design 集合、本机外观索引、cq-design 的实测机位及兼容的本机模组版本。换版前核对 cq_studio.py 中的版本目录和本机结构。请先将上一轮 work/output/cq-pie/photos、audit 和最终画册另存归档。每轮使用独立的新会话名，确保没有其他编辑器会话。下例使用 s2。

```powershell
node tools/cq_join_boss.mjs
python -B -X utf8 work/devkit/cq_atelier.py
python -B -X utf8 work/devkit/cq_angles.py
python -B -X utf8 work/devkit/cq_studio.py start s2
```

等待该会话 adk.log 中显示引擎初始化完成。status 应当显示目标编辑器和空闲的 TestMapArea。按顺序挂载、进入 PIE、等角色和 GameData 就绪、装配统一主题并拍摄。

```powershell
python -B -X utf8 work/devkit/cq_studio.py status s2
python -B -X utf8 work/devkit/cq_studio.py mount s2
python -B -X utf8 work/devkit/cq_studio.py play s2
python -B -X utf8 work/devkit/cq_studio.py setup s2
python -B -X utf8 work/devkit/cq_studio.py capture s2
Get-Content work/output/cq-pie/progress.json -Encoding UTF8
```

capture 异步运行，后面也可仅加一组或多组编号。只有 progress.json 的 status 为 done 才表示所选批次结束。若为 error，先查看异常并保留该批次截图。几何检查按文件摘要增量重跑，完整发布前要求全部 15 组数据齐备。

```powershell
python -B -X utf8 tools/cq_pie_geometry.py
python -B -X utf8 tools/cq_pie_release.py
python -B -X utf8 work/devkit/cq_studio.py wrap s2
python -B -X utf8 work/devkit/cq_studio.py stop s2
python -B -X utf8 work/devkit/cq_studio.py shutdown s2
```

wrap 恢复主题原始条目并销毁摄影实体。shutdown 在退出 PIE 后重新载入未修改的 TestMapArea，检查未保存内容后关闭专属进程。等该进程结束，运行 `python -B -X utf8 work/devkit/cq_studio.py cleanup s2` 核对原地图摘要和临时挂载清单，移除本轮临时副本。

## 交付目录

outputs/方舟工坊实测/长情群分享/DevKit实景漫游 旁边的 ZIP 可整体复制。解压后打开 index.html。左右切换照片，上下切换场景，空格播放或暂停，F 全屏，Esc 返回。逐镜核对.csv 记录每张 PNG 的 SHA-256 和预期显示数量。随附的合一模板保留原模组编号，未写入测试用的临时主题槽。
