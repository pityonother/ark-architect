# 支撑、吸附邻件与模板预排序

在本机 ASA DevKit 101.4.350.866339（UE 5.8.3）的编辑器 DLL、配套 PDB 和构件蓝图上离线核对。没有运行游戏、编辑器或蓝图，也没有改动 DevKit 和原模板。以下是编辑器内的几何候选及风险提示。自动建造是否成功必须由游戏确认。

## 可以确认的原生条件

- `APrimalStructure::IsAllowedToBuild` 在 +0x246E 至 +0x24EF 检查构件运行时地基标记、条件地基标记、`FPlacementData.bSnapped` 和 `bSnappingRequiresNearbyFoundation`。独立地基绕过此处的邻近地基检查。已吸附的普通件和条件地基在要求邻近地基时进入检查。还存在蓝图父件回调、限制建造区域对支撑距离的覆盖、唤醒休眠支撑链后重试等分支。
- `FPrimalStructureSparseClassData` 构造函数在本机版本的 RVA 0x17021D0。+0x0809 将 0x777 字节设为 9，对应第 3 位的 `bSnappingRequiresNearbyFoundation` 默认为真。+0x080F 将 0x700 的 `MaximumFoundationSupport2DBuildDistance` 设为 950，0x704 的附加距离默认为零。蓝图如显式写入值则优先采用。目录中 339 类覆盖为 1,110，14 类覆盖为 1,550。3 类树平台额外提供 2,300 距离。142 类关闭邻近检查。
- `GetNearbyFoundation` 在原位置和垂直偏移 ±5,000、±10,000 处发起五次查询，查询球半径为 5,000。+0x082E 至 +0x089F 根据 X 和 Y 求平面距离。待放件上限与候选地基的 `AdditionalFoundationSupportDistanceForLinkedStructures` 以单精度相加，比较严格为 **水平距离小于上限之和**，等于上限时不满足。候选还需具有运行时 `bIsFoundation`，或由 `BPTreatAsFoundationForSnappedStructure` 特许。栅栏地基还要求待放件具有 `bUseFenceFoundation`。
- `GetNearbyFoundation` +0x08D7 至 +0x094F 在存在候选父件时检查 `Internal_IsInSnapChain`。该函数有同一实例快速判断和防循环标记，并遍历运行时 `LinkedStructures`。没有候选父件时可跳过这一步。因此离线发现断链只作复核提示。游戏按查询返回次序取可用候选，编辑器选近处候选并显示路径。
- `FinalStructurePlacement` +0x1262 至 +0x1437 会重置条件柱的地基标记。已吸附时，直接父件是独立地基才可经这条分支获得标记。父件也是条件柱时不能逐层传递。之后还会用两组 `MultiTraceSingle` 检查实际接地或接触独立地基。上层柱若有连接路径可以归类为链内构件，同时保持其独立支撑能力未确认。

## 几何候选怎样生成

`GetSnapToParentStructures` 中 +0x01D8 尝试当前件吸向另一件，失败时 +0x02D0 还会尝试反方向。`IsValidSnapParent` +0x0108 检查对方 TO 点，+0x01E3 检查自身 FROM 点。任端标记 `bInvalidForStructureLinking` 且两端均未强制链接时，不能作为链接候选。普通分支在 +0x036D 将吸附位置与待放位置的三维距离转为单精度，超过 10 才拒绝。仅在任一方要求 `bEnforceStructureLinkExactRotation` 时，+0x0668 才比较偏航角差是否超过 3°。这是链接候选的容差。单独的严格姿态核对仍使用位置误差不超过 1、三轴角度差均小于 0.25°。

编辑器用构件蓝图的真实吸附点生成候选，再按上述分支过滤，通过连通分量和最短路径提供逐件可追踪的几何线索。原模板没有记录实际的父件、玩家权限、地形、水面、世界中的外部支撑或运行时地基标记。现有实现不执行碰撞场景查询、动态覆盖、特殊返回值、运行时插槽占用和服务器代码。球形查询范围之外只给出高度复核提示。模板中未绑定地面证据的地基仍按候选计算。就近地基和可能直连的柱子均需回到游戏确认。

`auditSupport(catalog, entries, progress, options)` 返回与原数组顺序相同的诊断。可选的 `options.links[i]` 收集任一方向的邻件下标，`options.parents[i]` 只收集待放件 i 能吸向的目标下标。调用前传入空数组即可。外部接地观测可经 `options.grounded` 按下标指定，缺失时为 null。单件查询通过 `inspectSupport(catalog, entries, index, {rows})` 复用结果。超过 5,000 件、过高局部密度或超过计算预算时返回未知。

## 静态回归

| 样本 | 件数 | 地基 | 直连柱 | 链内距离符合 | 待复核 | 超距 | 豁免 | 未知 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Wikily 5 份 | 4,296 | 366 | 7 | 3,357 | 545 | 0 | 21 | 0 |
| 去重本机 18 份 | 1,969 | 234 | 0 | 1,246 | 424 | 0 | 64 | 1 |
| DevKit 自带 16 份 | 11,820 | 670 | 156 | 7,341 | 3,459 | 0 | 194 | 0 |

本机 19 份原模板中有 1 份与 Wikily 重复。去重比较了标准化模板文本及按类、位置、旋转和翻转标记排序的几何记录。Wikily 中的 545 件都需要核实柱底，本机留出样本中 357 件涉及柱底，另有 67 件未找到已知独立地基。待复核数量是构件数，可能有多件依赖同一个柱脚。

DevKit 自带的 11 份默认及 5 份精选模板中，11,684 件姿态吻合，22 件仅位置吻合，103 件未匹配，11 件无法确定。静态碰撞检查覆盖 11,820 件，未出现截断。碰撞模块报告 322 对重叠、266 对可能相交。自带模板也常用穿插拼接，尤其是大门框与墙、天花板间、栏杆间。不能将这些提示直接当作建造失败。

## 文件序与预排序的独立比较

每 5 个位置分为一组，无跳过、重试和实际可建造性推演。下表对每件只记最早的单向几何候选。最后一列另给允许反向几何候选时位于更早位置的数量，包含同组在前。不能据此认定游戏会依次建造、卡住或遗漏。

| 来源与次序 | 前组已有 | 同组在前 | 同组在后 | 后组才有 | 无单向候选 | 任一方向在前 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Wikily 文件 | 4,052 | 72 | 37 | 113 | 22 | 4,272 |
| Wikily 预排序 | 3,479 | 330 | 118 | 347 | 22 | 3,951 |
| 本机文件 | 1,735 | 140 | 22 | 10 | 62 | 1,886 |
| 本机预排序 | 1,622 | 226 | 34 | 25 | 62 | 1,854 |
| 自带文件 | 10,843 | 397 | 163 | 221 | 196 | 11,401 |
| 自带预排序 | 9,889 | 586 | 212 | 937 | 196 | 10,599 |

将基底类、条件柱、仅带栅栏地基标记的类、允许自由放置者和未知类分开后，明确要求吸附或主吸附位的非基底件中，预排序后单向候选位于更早位置的数量分别为 3,400/3,683、1,591/1,621 和 8,941/9,350。允许反向候选时分别为 3,527、1,591 和 9,058。详细数字见 `order-statistics.json` 和 `bundled-statistics.json`。

## 复测

以下命令在工作区根目录运行。八组独立断言覆盖树平台加成、严格边界、悬挑、断链、柱子、栅栏、外部接地、双向链接及两套演示建筑。四块连续天花板产生 1,200 单位悬挑，超出默认的 950 单位。将测试上限设为 900 时，正好相距 900 的第三块同样被标记为超距。

```powershell
node --test work/support/tests.mjs
node work/support/holdout.mjs
node work/support/ordercheck.mjs
node work/support/ordercheck.mjs --bundled
python -B work/support/read.py FPrimalStructureSparseClassData 'foundation|ground|link'
python -B work/support/read.py FPlacementData 'snapped|parent'
python -B work/support/read.py asm GetNearbyFoundation 82e 94f
python -B work/support/read.py asm FinalStructurePlacement 1262 1437
```
