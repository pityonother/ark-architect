# 模板锤的建造顺序和批次核对

## 读取范围

本机 ASA DevKit 101.4.350.866339 的 ShooterGameEditor-ShooterGame.dll、配套 PDB、StructureBP_TemplateTool 和构件蓝图。仅从磁盘读取，未启动游戏、编辑器或 PIE。表中数值为本机版本模块的相对地址。运行时更新、服务器设置和模组覆盖均可能改变结果。

| 所在方法 | 定位 | 观察结果 |
|---|---|---|
| APrimalStructureGhost::ConvertToTemplate | 0x177ee60 | +0x1646 读取地基位，+0x170d 读取栅栏地基位，+0x19bd 和 +0x1ad2 两次排序 |
| APrimalStructureTemplate::GetTemplateUploadData | 排序调用位于 0x1828faa 和 0x18290c0 | +0x47e 和 +0x58c 同样拆分两组。首组方向字节初始化为 0，第二次调用复用同一地址 |
| SortEntriesForBuilding | 0x183a9f0 | 输入方向为正 Z，阈值 0x4b。整数高度键升序，组内按下述比较器排序。+0x2e0 到 +0x2e8 反转方向 |
| SortEntriesByLocation | 0x183a400 | +0xfb 读取 Loc.Z。加倍、减 0.5、按最近偶数舍入到整数后右移 1 位，在普通坐标范围内等效向下取整。+0x200 至 +0x20f 依次查找与代表键之差绝对值严格小于 75 的首个已有组，未命中才创建新组 |
| 组内 IntroSort 比较器 | 0x1814a20 | 条目步长 0x140，偏移 0x30、0x38 读取 Loc.X 与 Loc.Y。+0x3a8、+0x405、+0xa1f 按方向比较二者之和。首组升序，此后交替。等分时排序不稳定 |
| APrimalStructureTemplate 构造器 | 0x1816df0 | +0x3cb 写入 AutoBuildBatchSize 为 5，+0x3d5 写入 AutoBuildBatchDelay 为 2.0。模板蓝图中未见对应覆盖。自动换肤有独立批量参数 |
| GetAutoBuildBatch | 0x1821540 | 每次从下标 0 扫描，排除 DisabledIndices 与 BuiltIndices，GetEntryBuildData 返回成功才纳入，满足批量上限或扫到末尾即停止 |
| GetEntryBuildData | 0x1822010 | +0xbb 调用 CanBuildTemplateEntry，并检查消费物品等数据 |
| TryBuildBatch 和 TryBuildEntry | 0x183d3d0 和 0x183d580 | 前者迭代本批并汇总成功索引，后者 +0xfc 再调 CanBuildTemplateEntry。服务器路径复用模板的放置数据并进入 IsAllowedToBuild，详见 collision/evidence.md |

通过 PDB 核对 APrimalStructure 的 bIsFoundation 为 0xfa9 第 7 位、FPrimalStructureSparseClassData 的 bIsFenceFoundation 为 0x775 第 2 位。分组依据是类默认值。某些柱也会进入第一组，是否实际提供支撑另行判断。FPrimalStructureTemplateEntry 包含构件、变换、翻转、变体、皮肤、染色和杂项等字段。样本中没有每次尝试的结果和时间轨迹。

## 编辑器处理

1. 不修改输入数组，保留原件索引和 snapOverrides。锁定底图视为既有建筑，排除后再准备候选序列。按读到的字段及分组比较器生成候选顺序，等分项单独标出。未找到本机构件类的条目待核。
2. 同时构造单向吸附候选和双向链路。收集一批时只使用先前批次已加入的构件。按原生扫描方式跳过尚缺前件的条目，下一批从头扫描。在批内逐件提交时再次判断同位重复。无新增条目时停止，剩余件保留原始编号供定位。
3. 离线资格判断是近似推演。默认假定独立地基可落地、备料齐全。需要吸附时要求有先前的正向目标，再按已建构件连通分量、地基标记、栅栏许可、水平距离和高度范围检查。已连接的柱不会因此自动成为新地基。显式要求地板或墙面的独立放置另看邻近候选。只发现反向连接时保留提示，不用它证明当前件可以落下。
4. 每列底柱模式以几何相连且水平偏移至多 10 厘米、下方高差超过 10 厘米的其他支撑柱为下段。没有下段的柱才假定接地。全部支撑柱模式故意使假设更宽。两者都不推断实际地形。可选的暂缓重叠模式把已建件的静态重叠视作需要暂停的条件，包含同批先落下的构件。默认只提示交叠，不因普通穿插拒绝导出。
5. 没有模拟实际库存、权限、地表射线、世界碰撞通道、服务器动态蓝图、落点调整、延时与失败后的目标清理。因此批次是可核查的离线示例。游戏截图和保存后的文件可以核对几何、数量与数据往返，无法验证真实服务器逐步施工时序。

## 交叉验证

| 来源 | 件数 | 默认排入 | 首轮跳过后又排入 | 每列底柱接地时排入 | 仅增加暂缓重叠时排入 |
|---|---:|---:|---:|---:|---:|
| Wikily 5 份 | 4,296 | 3,737 | 1,268 | 4,291 | 3,729 |
| 去重本机 18 份 | 1,969 | 1,537 | 327 | 1,894 | 1,530 |
| DevKit 自带 16 份 | 11,820 | 8,355 | 1,670 | 11,814 | 8,222 |

首轮跳过指首次扫描到该件时尚不满足推演条件。每种假设都从同一份原始模板重新计算。只有 8 个 Wikily 构件在文件与预排序中恰好位于相同下标，不能把文件原序当成服务器建造日志。复核过程中另检查排序单调性、前件和地基在之前批次已出现、批量上限、无重复调度、总数守恒、导出前后数据一致。

- Wikily #2054 有 98 件条件柱，默认无独立地基起点。假设 33 件底柱接地时，全部 390 件可排入 78 批。
- #405 的 #128、#166、#205 为同一直线上的三段扁木柱，彼此之间能严格对位。两端仅有反方向连接到外部件，严格方向推演暂时缺少起点。
- #452 主体的 #735 与 #1000 为细扁泰克柱，分别可查到反向邻件 #655、#700 和 #897、#951。现有候选中没有正向落点。实际建筑已经存在，可能涉及施工过程中使用的临时构件、已移除支撑或未建模的放置模式。
- 编辑器原创 351 件庭院可排入 71 批，43 件小屋可排入 9 批。两个示例均无静态重叠提示。样本统计不包含这两份原创建筑。

## 复测

在 work 文件夹运行下列命令。静态查证步骤使用本机 DevKit，另需 Windows DbgHelp、pefile、capstone 和配套符号。网页无需安装这些工具。

```powershell
python native/symbols.py
python order/find.py
python order/read.py APrimalStructureTemplate 'AutoBuild|BuiltIndices|DisabledIndices'
python order/calls.py SortEntriesForBuilding SortEntriesByLocation
python order/read.py asm GetTemplateUploadData
python order/read.py asm SortEntriesForBuilding
python order/read.py asm SortEntriesByLocation
python order/read.py asm 0x1814a20
python order/read.py asm GetAutoBuildBatch
python order/read.py asm GetEntryBuildData
python order/read.py asm TryBuildBatch
node --test order/order.test.mjs
node order/study.mjs
node order/export-demo.mjs
python test_planning.py
```

study.json 仅含汇总数据及公开样本分项。未附加本机私人模板、游戏程序、原生二进制或符号文件。
