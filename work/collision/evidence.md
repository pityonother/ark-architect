# 建筑静态碰撞复核

## 数据来自本机 DevKit

只读解析未烘焙的蓝图组件、网格 BodySetup.AggGeom 和编辑器 DLL 与其配套 PDB。未启动游戏或编辑器，未修改模板、DevKit 或存档。

从父蓝图到子蓝图按组件名称应用 StaticMesh、RelativeLocation、RelativeRotation、RelativeScale3D 覆盖。优先用 CollisionMesh、DoorCollisionMesh 等专用碰撞组件，保留同一构件的多块形体。缺少专用组件时检查 StructureMesh 的简单碰撞。网格的 ConvexElems 直接使用 VertexData、IndexData 和局部变换。BoxElems 采用 Center、Rotation 和 X/Y/Z 全尺寸。球体和胶囊体以外包盒近似。没有简单碰撞时仅在放置范围可读的情况下使用 PlacementEncroachmentBoxExtent、PlacementEncroachmentCheckOffset 和 PlacementTraceRotOffset 构造一个中心探针。该探针仅表示核查区域。运行时还可能使用 PlacementTraceScale 探测更多位置。

本次构件目录共 728 类。551 类有独立碰撞组件，156 类取主网格的简单碰撞，上述两组中 7 类包含近似球体或胶囊体。15 类仅有放置探针，6 类缺少可靠形体。读取了 170 个网格包中的可用几何，共 264 组去重后的局部形体。origins.json 保留组件来源、原始资产路径及变换。shapes.json 的 classes 是构件类到 models 下标的映射，其中 v 是顶点，e 是去除共面三角形内对角线的边索引，n 和 d 是独立面法线与边方向。

## 模板的放置检查路径

placement.py 在磁盘解析匹配的调试符号和导入映像，不连接运行中的程序。placement-symbols.txt 为本机实测。下列函数内偏移只对应当前 DevKit 构建。

- TryBuildEntry 在 +0xfc 调用 CanBuildTemplateEntry。+0xe6 第六参数 IsServer 为真。
- CanBuildTemplateEntry 在 +0x61b 到 +0x623 取得构件类默认对象。+0x630 和 +0x637 写入 FPlacementData.TemplateStructure、TemplateIndex。后续写入变换后的位置和旋转。
- +0xa62 使用虚函数表偏移 0x13c0。APrimalStructure 主表 RVA 0x247d680 的相应函数指针为 RVA 0x173eee0。该值与符号 IsAllowedToBuild 的地址吻合。派生类或模组可能提供重写。该调用 bFinalPlacement 为真，bDontAdjustForMaxRange 为假，bUseOriginalOutPlacementData 取 IsServer 的值，BuildingPawnOverride 为空。返回值大于零才通过这里的结果判断。
- IsAllowedToBuild 的 +0x663 分支在复用原始数据且未吸附时，根据 TemplateStructure 选择 ForcePlacedOnFloorParentStructure 或 FloorHitActor，无模板时走 ParentStructure。+0x761 有模板的路径略过 SetSnapPreviewOverride。
- +0x151b 至 +0x156a 的普通侵占检测受附着坐骑、替换已有非幽灵建筑、FPlacementData.bDisableEncroachmentCheck、稀疏类数据 bUsePlacementCollisionCheck、世界状态 bDisableStructurePlacementCollision 等条件影响。吸附点还可能忽略父件或设置另一组探测尺度。
- +0x17b8 进入 CheckNotEncroaching。普通检查失败、未吸附、允许调整且 PlacingAlignmentMode 大于零时，+0x180c 调用 AdjustPlacementOnCollision，并可能于 +0x19d7 重查。+0x1a87 还有独立调整路径。+0x6698 和 +0x669f 附近仍有 Blueprint 回调。模板路径没有无条件跳过碰撞的证据。

## 离线过滤逻辑

checkPlacement 与 checkCollisions 使用同一对称判交函数。先以包围盒粗筛，再用凸多面体分离轴定理检查两侧面法线和所有非平行边方向的叉积。collisionWire 返回变换到模板世界空间的线段端点，保留 UE 坐标轴。三者都处理俯仰、偏航、滚转和局部 X 翻转。

以下数字是编辑器预览策略，无法从它们推断服务器允许放置的阈值。

- 投影重叠不超过 0.15 厘米视为相切。每组凸包对记录最小分离位移 depth、相对较窄投影的穿入比例 fraction、沿各轴将两侧投影各内缩总宽 7.5% 后的余量 core。复合构件选取 core 最大的凸包对。depth 仅针对选中凸包对。
- 同类同朝向且中心误差小于 0.25 厘米会提示重复放置。其余先排除已知忽略标签与特定挂墙构件。一般交集要求 core 至少 0.5 厘米且 fraction 至少 0.8。同类同向部分重叠在 depth 大于 2 厘米、fraction 大于 0.02 时也复核。同类不同朝向在 core 大于 10 厘米且 fraction 大于 0.20 时复核，防止漏掉同心反向三角板。
- 若任一方向存在匹配的蓝图吸附解且位置差小于 1.1 厘米、各角度差小于 0.25 度，则作为兼容接缝排除。这是减少误报的启发式处理。刻意穿插、圆弧错叠、变体、皮肤替换和动态组件都可能导致额外提示或漏报。
- overlap 代表静态形体交叠，possible 包含探针、近似外包体、支柱贯穿、特殊放置规则及其他低置信情形。unknown 表示缺少静态依据。checked 计有形体的构件数，pairs 计粗筛后的候选对。truncated 表示达到计算保护上限。所有提示都只能供复核，地形、世界碰撞通道、运行时条件和服务器判定须由游戏验证。

## 独立复核

在项目根目录运行 `python -B work/collision/extract.py` 重建缓存，`python -B work/collision/placement.py` 核验符号。运行 `node work/collision/collision.test.mjs`、`node work/collision/validate.mjs`、`node work/collision/bundled.mjs` 依次检查专项用例、Wikily 与去重本地模板、DevKit 自带模板。

| 数据集 | 构件 | 有形体或探针 | 初始相交对 | 过滤后静态重叠 | 过滤后可能相交 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Wikily 5 份 | 4,296 | 4,296 | 8,225 | 13 | 6 |
| 去重本机 18 份 | 1,969 | 1,968 | 2,011 | 7 | 28 |
| DevKit 自带 16 份 | 11,820 | 11,820 | 27,638 | 322 | 266 |

Wikily 的 97 类均有专用碰撞或主网格简单碰撞。本机 34 件只用探针，1 件 AwesomeTeleporters 模组构件未知。前两组 6,264 个可检查构件均通过同位置复制和移动到远处的对照。抽查 964 个单件及全部 DevKit 提示与整栋结果一致。所有数据集均未触发截断。results.json 与 bundled-results.json 保留聚合结果，未保存本机原模板。

DevKit 第 8 号模板（从零计数）第 135 与 131 件石天花板均在 z=300，偏航分别为 60°、45°，实际同层交错约 20 厘米。此类弧形拼接可能是作者有意设计。旧统计的 118 对未含同类旋转交集，更新后为 322 对。
