# 模板锤皮肤参数与本地预览

这份记录针对长情群的 16 份模板。按建筑件计，共有 1,075 件在 `VRT` 之外还带有字符串参数。以下规则来自本机 DevKit 的可编辑蓝图、模组蓝图及模板原始参数。它们用于解释预览，不能证明正式服务器一定会补上皮肤。

| 参数 | 件数 | 已确认的效果 |
| --- | ---: | --- |
| `BSE` | 133 | 108 件改变尺寸，24 件翻转两个轴，1 件保持原尺寸 |
| `11768850` 与 `\|hyperrocks\|T\|\|\|` | 931 | 额外材质选项为空。其中 12 件另有 `VRT^1`，仍须选择对应变体 |
| Clear Glass 的 `-0.5` | 11 | 玻璃材质的 `OpacityMin` 变为 0.09 |

## BSE 如何改变外观

原版蓝图位于 `/Game/PrimalEarth/Structures/Skins/StructureSkinBase`。从 `LoadSkinData_-_Float` 以 `BSE` 为键读取数组，索引从 0 开始。

| 索引 | 蓝图 | 规则 |
| --- | --- | --- |
| 0、1、2 | `GetSkinRotation`、`ApplySkinVariants` | X、Y、Z 分别接入 `MakeRotator` 的 Roll、Pitch、Yaw，单位为度，缺少时取 0 |
| 3 | `GetSkinScale` | 缺项或等于 0 时取 1，再按该皮肤的 `SkinScaleExtents.X/Y` 限定范围 |
| 4、5、6 | `GetSkinFlipScale` | X、Y、Z 分量默认均为 +1，数值大于 0 的轴改成 −1 |

`SkinBase_-_PreSkinChange` 调用 `AddRootComponents`、`RotateSkin`、`ScaleSkin`、`FlipSkin`。缩放和翻转受皮肤自身的 `CanSkinScale` 和 `CanSkinFlip` 分支控制。后两种操作均将三轴符号分别乘上同一个缩放值，再设置根节点的相对缩放。读取不到对应皮肤的限制时，保留原始请求值及未验证状态，不能拿某一套皮肤的上限套到其他模组。

### 枢轴和旋转顺序

1. 普通皮肤挂到建筑的 `RootComponent`。装饰箱多一层 `DecorBoxCorrector`，位移为零，Pitch 为 −90°，缩放为 1。箱子本体网格的非单位缩放不参与这一步。
2. `ApplySkinVariants` 以第一个选中变体的 `RootLoc` 和 `RootRot` 确定 `SkinAttachRoot`。位置直接来自 `RootLoc`。旋转用 `VictoryCore.BPRTransform(R, RBasis)`，其中 `R` 是 BSE 旋转，`RBasis` 是 `RootRot`。本机公开调试符号对应的数学调用为 `VectorMatrixMultiply(out, R, RBasis)`，采用 Unreal 行向量约定。
3. 子网格以 `KeepRelative` 挂接。BSE 缩放和翻转影响网格相对位置及几何，不能把整个建筑坐标或皮肤根位移一起缩放。单轴镜像要处理法线和面朝向。

若使用工坊的列向量表示，令 `C` 为上述箱体校正矩阵，普通建筑取单位矩阵。下面的结果仍在建筑局部空间，之后才应用建筑在模板里的位置和朝向。

```text
R = rot(Pitch=p[1], Yaw=p[2], Roll=p[0])
M = rot(RootRot) @ R @ diag(scale * flipXYZ)
meshOrigin = C @ (RootLoc + M @ MeshLoc)
meshAxes   = C @ M @ rot(MeshRot) @ diag(MeshScale)
```

本批 BSE 的前三项均为零，模板能检验缩放和翻转。非零复合角度的顺序依据蓝图接线和原生矩阵运算。

### 本批样例

| 模组与外观编号 | 件数 | 原始参数及解释 |
| --- | ---: | --- |
| 1338202 / 115 | 8 | 泰克灯 `VRT^3` 的请求缩放 1.5，在该皮肤 0.5 到 5 的范围内 |
| 1247925 / 3591 | 3 | 中型装饰箱 `VRT^15`，请求缩放 5，正好是该皮肤 0.1 到 5 的上限 |
| 1308587 / 2 | 97 | 中型装饰箱 `VRT^1`，请求缩放 1.3 到 8，共 31 个取值，均在 0.1 到 10 的允许范围内 |
| 1263098 / 3335 | 25 | 缩放范围为 0.1 到 5，允许翻转。24 块倒三角泰克屋顶 `VRT^2` 的 `0\|0\|0\|0\|1\|0\|1` 表示原尺寸且 X、Z 同时翻转。另 1 根泰克柱的缩放为 1 |

泰克灯可用来检查是否重复叠加模型变换。`/Game/PrimalEarth/Structures/Electric/TekLight` 的 `RootComponent` 与 `MyRootTransform` 都指向 `SceneRoot`。本体 `StructureMesh` 的 Pitch +90°、缩放 (2, 2, 3.5) 只属于灯的原网格。1338202 的 `Light_Tek` 第三个变体使用 `SM_Parts_Sign_Light_063_D_03`，根位移、根旋转和网格位移均为零，网格 Pitch −90°，网格单位缩放。

## 变体编号要按皮肤蓝图解释

| 皮肤 | 模板锤编号 | 实际数组下标 |
| --- | --- | --- |
| 1338202 / 115，灯笼4 | `VRT^3` | `Variants[2]` |
| 1176885 / 1005，Floral Arches | `VRT^1` | `Variants[0]` |
| 1247925 / 3591，Bioluminescent Light Pink | `VRT^15` | `Variants[15]` |
| 1308587 / 2，pink tree | `VRT^1` | `SkinVariants[0]` |
| 1376200 / 6，精灵木屋顶 | `VRT^1` | `Variants[0]`，Circular |
| 1263098 / 3335，倒三角屋顶 | `VRT^2` | `Variants[2]`，Top Beam Only |
| 1263098 / 3335，正三角屋顶 | `VRT^5` | `Variants[5]`，No Ornament & No Beams |

前两者使用原版 `StructureSkinBase_MultiSwap.GetCurrentVariantData`。编号 0 表示基础造型，正数减 1 后再读取变体。Modern Plaster 的 `SkinBase_-_GetSkinVariants` 在传入的索引数组非空时调用父类。

Botanist 的四个蓝图都继承 `CustomStructureCosmetic_MultiSwap_Botanist`。它覆写了 `LoadVariantIndices` 和 `GetCurrentVariantData`，将 `VRT` 转为整数后直接索引变体。缺省值和 0 都对应数组第一项。装饰箱的 NormalVegetation、BioluminescentVegetation、SpecialFlora、FallingLeaves 分别有 116、101、42、30 个选项。若工坊内部编号从 1 开始，保存时须映射回该模组的模板编号。模组名称或 `bUseMeshForPreviewOnly` 单独都不足以判断其他皮肤的索引规则。

### Trees 的默认枝条与粉色花树

本机版本 9404131 的 `StructureSkinBP_treesfleury` 继承 `StructureCosmeticBase_SingleSwap`。原版 `StructureSkinBase_SingleSwap.SkinBase_-_GetSkinVariants` 对正数编号减 1 后读取 `SkinVariants`。编号 0 使用默认组件，本例为 `MyStaticMesh` 引用的 `Lemon_Fruit_Branches`，相对缩放为 0.05。编号 1 至 4 分别为 pink tree、white、pink、red。前一个 pink tree 和后一个 pink 对应不同的模型路径。

群模板的 99 棵树均为 `VRT^1`，引用 `/Trees/vegetation/arbrefleuri/rose/rose`。根和网格的平移、旋转均为零，网格缩放为 1，没有额外粒子或材质覆盖。97 棵另外使用 BSE 缩放，2 棵保持原尺寸。该模型的唯一常规 LOD 只保留了树干的 3,778 个三角形，花叶槽的面数为零。

在同一模型的 Nanite 数据中，根页和 250 个流式页共含 14,364 个簇。只取 `LODError == 0` 的最高细节层可还原 878,240 个三角形。其中材质槽 1 有 2,591 个簇，650,464 个顶点、325,232 个三角形，恰好组成 162,616 张独立花叶四边形。这组数据使用双面遮罩材质 `AS30_Flower03Back_dif_su_Mat1`，纹理为 `AS30_Flower03Back_dif_su`。简化时应成对保留每张花叶的三角形与原 UV。

工坊按流式簇的原始顺序，每 12 张取 1 张，并保留六个方向上的极值花片，合计 13,555 张。预览时将每张花片绕中心放大 3.1 倍并限制在原始花冠边界内。该版本唯一的 BC1 颜色图没有可用的透明通道，边缘遮罩由花瓣相对底色的对比度近似。花片密度、遮罩、风动和照明都可能与实机不同。

### Astraeos 的双扇门

1183089 版本 9416108 的 1 号恐龙门和 2 号双开门各登记一扇门叶，Y 方向分别偏移 100 cm 和 50 cm，网格半宽约 103.5 cm 和 55 cm。根据本机已有的双开门组件记录和这两个网格的尺寸，工坊在合门预览时沿局部 Y 轴镜像补出另一扇。该处理仅适配这两个版本和尺寸已核对的单扇网格。模板的 48 条门记录不增加，轴心与实际开合动画仍需实机核对。

### 东方与精灵建筑的材质

- Oriental Sanctum 版本 9403504 的 3331、3335 均继承 `CustomStructureCosmetic_MultiSwap_GoldenDynasty`。它直接读取 `Variants[VariantIndices[0]]`，缺省为第 0 项。3335 的倒三角屋顶第 2 项带一根独立横梁。X、Z 同时翻转时，横梁的局部坐标也随根节点从 (120, 0, 193.5) 变为 (−120, 0, −193.5)。普通三角顶第 5 项没有装饰和横梁。
- 3335 的金色材质覆盖为 `GoldMat_Main_MI`，黑色底图配合 `Color0` 的线性值 (0.484375, 0.253411, 0)、`Color0_RedIntensity=2` 和 `ColoMask_0_GoldenDynasty`。单独读取黑底贴图会丢失金色。该模组的 `StoneMatChange` 还要求 `IsStoneBP?` 和 `floatParams[0] == 1`，本批模板未提供这一浮点参数。
- Elven Structure Skins 版本 9464008 的 5、6、13 均继承 `StructureSkinBase_MultiSwap_Child_Elven`，外观选择沿用原版 MultiSwap。6 的缩放上下限均为 1。其 162 件 `VRT^1` 中有 138 件圆饰屋顶，另外 24 件双门框为 Doorway Double Short。材质 `LightWood_Inst` 的两个槽分别使用红、绿分区遮罩，双门框附加网格使用白木材质和蓝色遮罩。
- 5 的 803 块方形、三角形天花板都给槽 0 的 `LightWoodPlanks_Inst` 设置了 `UsingColor1=1`、`Color1=#FFF6F0` 和 `T_Green_VT1`。这些设置来自变体材质数据，不能仅凭模板没有额外字符串就省略。

## 灯笼与落叶的渲染依据

### 灯笼4

灯笼材质来自 `/ZSJZ_skin/Structure/ZS/LUMP/CZ/T_Parts_Sign_Light_063_D_01_BCCZ`。父材质 `LUMP_CZ` 的「基础色」「法线」和 `ROM` 参数分别接同目录的 `_BC`、`_N`、`_RMEA` 贴图。双面遮罩阈值为 0.3333。

附加的 `NS_Lamp_LIGHT` 通过 Niagara 组件渲染器控制光源。灯笼4 的变体没有单独覆盖参数。系统默认启用无阴影光源，聚光灯关闭。读到的默认值如下。

| 字段 | 数值 |
| --- | --- |
| `LIGHT_Color`、`LIGHT_Temperature` | HDR 线性值 (12, 4, 0.8)，2200 K |
| `LIGHT_Radius`、`LIGHT_Exponent`、`LIGHT_IntensityMult` | 1200 cm、5、1.1 |
| `LIGHT_MaxDrawDistance`、`LIGHT_MaxDistFadeRange` | 3000 cm、400 cm |
| `NON_SHAD_LIGHT_OFFSET` | (0, −35, 0) cm |

这些值是系统输入。实时点光的最终亮度还受到 Niagara 运行逻辑、灯具状态和场景曝光影响。

### Botanist 浅粉发光落叶

`StructureBP_FallingLeaves` 的中型箱基型网格仅作放置预览，缩放 0.1。真实变体 `Variants[15].Components[0]` 另行引用 `SM_Yucca_Flowered_Ex`，缩放 0.5。加上 BSE 的 5 倍，最终静态植物为原网格的 2.5 倍。叶和树皮使用不同材质槽，基础纹理都在 `/Game/Extinction/Environment/Desert/Vegetation/Foliage/`，文件为 `T_Yucca_Flowered_BC` 与 `T_Yucca_Flowered_Bark_BC`。

该变体还引用 `/Vines/ParticleEffect/LeafParticle`，相对缩放 5。`User.Linear Color` 绑定材质的 `Leaf Colors`，输入线性 RGBA (0.458333, 0.136068, 0.416354, 1)，约合 sRGB `#B567AD`。`User.EmissiveBrightness` 绑定 `LeafBrightness`，该变体取 4。若错用数组下标 14，会变成白色发光落叶。

**图集和网格**　`GreenLeaves` 继承 `RedLeavesMI` 和 `MM_Leaves_wind`。材质使用 `/Game/Effects/Textures/FoliageParticleLeaves/HonduranMahogany_Leaves_Atlas_{BC,O,N,L}`，其中 O 为遮罩。Niagara 的 Sprite 渲染器记录了 `SubImageSize=(2,2)`，实际 BC 和 O 图集为三片叶横向排列。模组的 Mesh 渲染器引用 `/Game/Effects/Meshes/FoliageParticleLeaves/HondurasMahogany_Leaves_03`。该网格有 57 个顶点、90 个三角形，UV0 范围为 U 0.36469–0.67974、V 0.13791–0.99842，取中间叶片。渲染网格时采用自身 UV，不能按 Sprite 的 2×2 规则裁切。

**可从模组确认的运动参数**　`LeafParticle` 的 `SystemUpdateScript` 在 `SpawnRate_BlowingParticles` 中用 150 乘以引擎的 `SpawnCountScale`，按帧时间累积并保留小数余量。满密度为每个系统每秒生成 150 片。系统使用世界空间 GPU 模拟，受重力、风力和气动阻力影响。固定剔除范围为各轴 ±1000 cm，不能据此推断实际出生范围。Sprite 缩放曲线初值为 0，约在寿命中点达到 1.22，结束时减到 0。

**仅供近似的参数**　DevKit 的 `/Game/Effects/Particles/FoliageParticleLeaves/NS_LeaveTree` 与模组共用相同的发射器标识和版本标识。该原版资源的球形生成半径为 300 cm，寿命为 12–15 秒，初始 Sprite 尺寸为 8–15 cm，重力 Z 为 −980 cm/s²，风速参数范围为 0–500，湍流周期为 3 秒。原版生成率只有每秒 15 片，模组已调整到每秒 150 片。其余 GPU 参数也可能有变化，特别是出生范围、速度和单片寿命。预览中的密度上限和动态效果不能当作正式游戏测量结果。

## Modern Plaster 的额外字符串

1176885 的 `StructureSkin_Tileset_Template_MU_Master_PB` 在 `Hyp_FormatData` 中依次拼接前缀、`DataValidator`、`VrntCats` 和 `VrntOpts`。布尔值由 `Hyp_B<>S` 转为 T 或 F。`Hyp_DefaultSaveDataValue` 的有效标记为真。`Hyp_GetAndDecodeSkinData_-_String` 和 `Hyp_ReturnUsedSkinDataEntries` 分别读取和遍历材质选项。

这批 931 件的完整字符串为 `|hyperrocks|T|||`，两个列表都为空。另一个 `11768850` 是模组写入字符串数组的辅助标记。两者都要原样保留。外观仍按建筑类型、皮肤编号和 `VRT` 选择。将来遇到非空列表时，应单独解析类别与选项配对，不能把所有带前缀的记录都当作默认外观。

## Clear Glass 的最小不透明度

1062233 / 210 的 `StructureSkin_ClearGlass` 在 `SkinBase_-_PostSkinChange` 发出 `Opacity` 消息。`ExecSkinNetMessage` 调用 `GetCurrentOpacity`，随后 `SetOpacityStructure` 和 `SetOpacityMesh` 在相关网格的材质槽 0 写入 `OpacityMin`。

- 有第二项时，直接取 `stringParams[1]` 的数值。
- 仅有第一项时，取 `0.59 + number(stringParams[0])`。
- 没有这两项时取模组的 `DefaultOpacity`，当前版本为 0.59。

本批 11 件均只有 `-0.5`，结果为 0.09。这个数是材质中的下限。若预览器采用常量透明度近似，视角反射、边缘亮度和游戏中的着色仍可能有差别。该规则只适用于这个模组的 Clear Glass。

## 复查与边界

本机研究缓存位于 `work/output/param-research/`，未纳入仓库。该目录的 `read_skin_graphs.py` 按节点导出索引和 PinId 双向匹配连线，生成 `StructureSkinBase.evidence.json`。加 `--lamp`、`--multi` 或 `--single` 可分别读取泰克灯、原版 MultiSwap 或 SingleSwap。对应模组蓝图由本机 `ReadMods.csproj` 读取。`effects.evidence.json` 和 `leaf.evidence.json` 分别记录灯光与落叶的主要参数。花树的本地几何提取逻辑见 [FlowerMesh.cs](../work/skins/indexer/FlowerMesh.cs)。其他机器复核时，可直接在 DevKit 中打开上面列出的蓝图和函数。

这些结论没有修改模板中的原始字符串、Mod ID 或模板锤的施工顺序。缺少模型资产时，单靠缩放和翻转参数无法确定原作者选用的几何形状。
