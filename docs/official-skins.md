# 官服能用的皮肤，模板锤能否自动还原

**官方曾把“服务器上完工后无法给模板套自定义皮肤”列为故障并发布修复。** 2025 年 10 月 29 日，Studio Wildcard 在 Template Hammer 条目下写道 “Fixed completed template not skinning with custom cosmetics on server”。同次还修复了完工皮肤页有时加载不出自定义外观的问题。[官方 PC 更新记录](https://survivetheark.com/index.php?/forums/topic/708761-asa-pc-patch-notes-client-v1043-updated-12222026/) · [官方主机更新记录](https://survivetheark.com/index.php?/forums/topic/715265-asa-playstation-patch-notes-client-v1042-updated-12222026/)

这条记录明确指向**完工后**的流程。长情遇到的服务器现象可能确实存在，但把它推广成“所有专服在所有阶段都按设计只认官方出品”缺少依据。历史修复也不能保证当前版本、每台服务器或施工过程中逐件应用都正常。

官方 v88.3 的规划模式记录还明确说，全息建筑的皮肤会随模板保存。能写进文件、服务器接受、施工时自动套用、完工选一次套用，以及另一客户端看到正确结果，要分开核实。单机保存成功只能回答其中第一项。[官方服务器更新记录](https://survivetheark.com/index.php?/forums/topic/773786-asa-server-patch-notes-server-v1045-updated-12222026/)

对本批群文件，最容易忽略的是两点。游戏自带的 5,567 条外观记录都没有单件变体参数。第三方外观有 1,510 条带参数。另外有 1,925 条第三方记录指向游戏自带的通用皮肤类，仍然依赖模组 ID 和系列号。只看类路径，容易把它们算成官皮。

## 三个层面要分开看

| 层面 | 怎么判断 | 可以得出的结论 |
|---|---|---|
| 游戏自带的建筑皮肤 | 群文件里的 Frontier、Steampunk、Tides of Fortune 都引用各自的 `/Game/Packs/…` 类，`skinId` 和 `skinVariant` 均为 0 | 本机 DevKit 有对应物品和结构皮肤资产。玩家是否有权使用相应内容，需看实际账户与游戏 |
| 第三方自定义外观 | 查看非零模组号、系列、具体皮肤类或通用类，再核对服务器准入 | 允许使用某个模组，仍要检查模板里的类能否解析、玩家能否选择或使用、每件参数能否应用 |
| 工坊统一主题 | 当前在本机 DevKit 注册到测试槽位 2，系列 7301 | 可验证一套主题下的批量还原。正式发布需要自己的身份，不能继承来源 Mod 的官方准入 |

官方说明已安装的自定义外观会在单人游戏及允许它们的服务器加载。官方审核可区分 PvE 与 PvP。允许显示、主动安装、账号拥有、服务器准入这几项应分别核对。[官方加载机制](https://devkit.studiowildcard.com/guides/game-framework-and-custom-cosmetics-overview) · [官方外观准入说明](https://devkit.studiowildcard.com/official-cosmetic-whitelist)

官方还专门说明，`OwnsCustomCosmeticMod` 会区分用户主动安装和动态下载。该说明只描述这个查询函数，不能据此断言模板锤每个环节都直接调用它。[DevKit 更新记录](https://devkit.studiowildcard.com/changelog)

## 查到的服务器设置

官方 PC 版 v34.49 记录了 `GameUserSettings.ini` 中 `[ServerSettings]` 的 `CosmeticWhitelistOverride`，可指定准入清单地址。启动参数 `-DisableCustomCosmetics` 可关闭自定义外观系统。另有 `PreventTemplateOnSaddle` 管理平台鞍上的模板建造。后者不能用于判断皮肤权限。[官方 PC 更新记录](https://survivetheark.com/index.php?/forums/topic/708761-asa-pc-patch-notes-client-v1043-updated-12222026/) · [官方服务器更新记录](https://survivetheark.com/index.php?/forums/topic/773786-asa-server-patch-notes-server-v1045-updated-12222026/)

在本机 DevKit 5.8.3 的 `ShooterGameMode.cpp.obj` 可读常量中，可对上这三项，还有 `WhiteListedCustomCosmeticModSkins`、`DoCustomCosmeticValidation`、`TempBlockCustomCosmetics` 以及下面两份官方清单地址。仅从名称不能确定后三项的配置方式、默认值或是否专用于模板锤。`PrimalStructureTemplate.cpp.obj` 中另有 `AutoSkinBatchSize` 和 `AutoSkinBatchDelay`，名称涉及分批处理，未见能据此判定皮肤来源的依据。

在本次查阅的官方更新记录、DevKit 指南、上面两个文件及 `ShooterGameEditor-ShooterGame.dll` 的可读设置名称中，**未找到只禁止模板锤自动套用第三方外观、同时允许手动套用的专用开关**。本机已导出的 `source-study/tool-graphs.json` 中两处 `IsDedicatedServer` 分支分别连到地基检测和持有者 Buff 的属性广播。该图只覆盖导出的蓝图，仍可能有其他原生逻辑。没有读取长情所在服务器的配置，也没更改任何服务器设置。

2026 年 12 月 24 日读取到的两份清单，HTTP 响应标注最后修改日期均为 12 月 23 日。按每条首字段的十进制 Mod ID 精确匹配并去重，未推断其余标志位的含义。

| 官方地址 | 不同 ID 数 | 群文件内 10 个第三方 ID | Dreamhouse 1375642 | Klinger 974416 |
|---|---:|---:|---|---|
| [PvE 清单](https://cdn2.arkdedicated.com/asa/OfficialPVECosmeticWhitelist.txt) | 919 | 10 / 10 | 有 | 有 |
| [通用清单](https://cdn2.arkdedicated.com/asa/OfficialCosmeticWhitelist.txt) | 900 | 10 / 10 | 有 | 有 |

两份名单都在更新，某个私服还可以采用不同的配置。这些查询足以说明官服准入范围包含第三方外观，**不能证明模板锤的专服批处理一定会应用它们**。如果模板锤在专服中对具体类、通用类或外观授权另有判断，光核对名单无法识别。

### 本机模板锤的可见调用

对 UE 5.8.3 开发构建中的目标文件做了符号和重定位引用核对。本机没有这部分完整的 C++ 源文件。下表只列存在的命名引用，不推断执行次数、分支条件或零售版的一致性。

| 阶段 | 方法 | 能核对的引用 |
|---|---|---|
| 上传 | `GetTemplateUploadData` | `SyncResolveReference`、`SortEntriesForBuilding`、`CompressTemplate` |
| 参数校验 | `FPrimalStructureTemplateData::Validate` | `FSkinNetMessageParams::ValidatedParams` |
| 放置 | `PlacedStructure` | `GetNetMode`，只能确认读取网络模式 |
| 候选、施工和完工 | `GetAvailableSkinsForTemplate`、`TryBuildEntry`、`TryAutoSkinning` | 均有 `RequiresDLCToUse`、`OwnsDLC` |
| 完工批量套用 | `TryAutoSkinning` | 还有 `IsValidStructureSkinTarget` 和 `MulticastBulkSkinApplication` |

因此需要把上传保留了哪些字段、服务端实际套上什么、其他玩家看到了什么分别取证。仅凭某方法中没有带 Official 的名称，无法排除内联、间接调用或其他构建中的限制。

## 群文件里的实际差异

用工坊的 [原生模板解析器](../work/exchange/native.js) 只读解析 `Downloads.zip`。17 个文件里有一对字节相同，去重后 16 份共有 17,994 件。作者字段只有 2 份写着“长情”，其余为“人类”或“Du”。这里统一称作群文件，模板署名也不能证明建造场景。

| 原始字段 | 件数 | 发现 |
|---|---:|---|
| 游戏自带皮肤 | 5,567 | Frontier 2,821、Steampunk 2,430、Tides of Fortune 316。全部四组 `skinData` 数组为空 |
| 第三方具体皮肤类 | 3,295 | 类名可见，仍需核对模组及版本 |
| 第三方共用 `StructureSkinCustomBP_C` | 1,925 | 位于 `/Game/PrimalEarth/Test/`，但有非零模组号及系列号 |
| 无皮肤、无额外系列号 | 7,202 | 建筑原貌 |
| `skin=None`，仅残留非零系列号 | 5 | 缺少可识别外观，保留原值，不猜测具体皮肤 |

第三方共 5,220 件，分属 10 个模组的 21 组模组号与系列号组合。1,510 件含非空字符串参数，579 件包含 `VRT^`，余下 931 件使用其他字符串编码。含 VRT 的记录还可能同时使用模组自己的字段。导入和回存应保留完整数组。

可以直接在样本中对照以下记录，编号均从原文件的 0 开始。

- **小木屋** 的 #0 是泰克天花板，使用 Frontier，两个 ID 为 0，无额外皮肤参数。整份共有 1,023 件 Frontier。**Aberration** 同时使用三套游戏自带皮肤。
- **00099** 的 #0 和 **风车—1** 的 #42 都是 `1176885 / 1008`。前者使用游戏通用类，后者指向该模组的 `StructureSkin_Tileset_Alabaster_Citadel_C`。两者底材和附加参数不同。仅凭文件无法断言哪份来自服务器、哪份来自单机。
- **00099** 的 #418 使用通用类、`1176885 / 1005`，同时包含自定义字符串和 `VRT^1`。**风车—1** 的 #118 使用 `1375642 / 48117 / VRT^25`。风车共有 263 件 Dreamhouse，其中 259 件带 VRT。

本次核对时，正式客户端 `ShooterGame/Binaries/Win64/ShooterGame/Mods/83374` 的实际目录与工坊本地登记表 `work/output/skins/index/registrations.json` 均能匹配 1062233、1176885、1287264、1338202、1375642，对应 3,183 件。另外 1183089、1247925、1263098、1308587、1376200 在上述位置未查到成套记录，对应 2,037 件。这是指定位置的快照，不能据此判断账号拥有权或其他机器的安装情况。

## 为什么官皮看起来更容易成功

下表由本机既有 DevKit 5.8.3 单人 PIE 的 `job.json`、`scene.json` 的位置匹配和真实实体读数交叉复核。列内成功按皮肤类、模组号、系列和全部参数同时正确计算。这里没有把群文件放到正式服务器施工。

| 同样的 12 块石地基 | 施工时直接套皮肤 | 施工关闭套皮肤，完工只选一次模板皮肤 |
|---|---:|---:|
| Frontier 与 Steampunk 各 6 块，均无单件参数 | 12 / 12 | 6 / 12 |
| 单一 Frontier，含不同 VRT | 0 / 12，系列都正确但参数为空 | 12 / 12 |
| Frontier 与 Steampunk 各 6 块，含不同 VRT | 0 / 12，系列都正确但参数为空 | 6 / 12，参数都正确，系列只中一半 |

这个差异与群文件相符。默认外观不需要额外参数，在施工时写入皮肤类就可能看起来完全正确。带 VRT 时只写入系列会退回默认款。完工选模板皮肤会传递单件参数，但同一个候选可能持续使用先确定的系列。原版皮肤也能发生混系列误套。[原版模板锤调用与逐件对照](hammer-skin-source.md)

同一套单机实验中，Dreamhouse 只有花园系列的 15 个小装饰箱全部对应。另一次混入两件家具灯具，17 个装饰箱的参数都正确，但两盏灯拿到了花园系列。此前[统一主题 43 件测试](atelier.md)在默认碰撞下只选一次模板皮肤，13 个小装饰箱都匹配。这个路径解决的是同一候选串系列的风险，仍需另测服务器准入和网络同步。

**复核路径**位于本机 `work/output/desktop/hammer-pie/native-logic-261224-1321/`。无参数对照使用 `plain/official-mixed-build` 和 `plain/official-mixed-menu`，两者条目相同。带 VRT 对照使用 `plain/real-frontier-build`、`plain/twin-frontier-menu`、`plain/real-official-build`、`plain/twin-official-menu`，每一对输入二进制相同。第三方装饰箱使用 `mounted/dream-15-garden` 和 `mounted/dream-box-menu`。取完工后的 `actors-01-after.json`，施工直接套用的场次取 `actors-01.json`。

## 本机双人联机与单机的同文件对照

把同一片 12 块石地基分别做成 Frontier、工坊统一主题和 Dreamhouse 原系列三个版本。使用同一台机器的 DevKit 5.8.3，默认碰撞、原速，关闭施工中套肤，完工后选择一次模板皮肤并确认一次。下列每个版本都用同一个原生文件在单机和 Listen 房主各跑一次，已核对二进制内容、上传后的字段、实际施工顺序和原生回存。每个数字都要求目标皮肤类、模组、系列和参数同时正确。

| 条件 | 单机实体与回存 | 联机房主实体与回存 |
|---|---:|---:|
| Frontier | 12 / 12 | 12 / 12 |
| 工坊开发主题 2 / 7301 | 12 / 12 | 12 / 12 |
| Dreamhouse 原系列 1375642 / 48115，外部资源仅挂载，第三锤 | 0 / 12 | 0 / 12 |
| 同一 Dreamhouse 文件，原版游戏数据，预加载后单独施工 | 12 / 12 | 12 / 12 |
| 同一 Dreamhouse 文件，恢复工坊游戏数据，预加载后单独施工 | 12 / 12 | 12 / 12 |
| 同一 Dreamhouse 文件，工坊游戏数据，预加载后按原顺序放在第三锤 | 未复测 | 12 / 12 |

预加载沿用 [Dreamhouse 的现有检查](../work/devkit/dreamhouse.py)，实际读取本机 9404233 版本 ModDataAsset 中的 11 条记录和四套蓝图的 SkinData。没有修改皮肤许可、上传数据或实体。恢复默认游戏数据时，已加载的自定义模组槽位为空。工坊游戏数据下仅有测试槽位 2。两者都曾完成原模组 1375642 的还原，所以单看槽位也不能预测实际结果。不同轮次还涉及冷启动、已加载资源和此前身处的场景，需避免单因果推断。

按最初的三锤顺序重跑时，文件字节、各组逐件施工顺序、角色站位和前置数量与第一轮一致。三组的联机房主实体和回存合计 36 / 36。**本机联机房主有原版锤成功还原第三方皮肤的实证。** 失败轮的上传记录也没有丢失系列或 VRT。应优先检查应用时的资源就绪状态和候选解析，再排查同步。

**观察端另有差异。** 首轮房主的 Frontier 和统一主题均完整。另一名玩家在两组首次核对时均只看到最后两件有目标皮肤类，12 件都缺少 VRT。两组套肤批次是 10 加 2。稍后角色离开再返回，两组均完整匹配，包括模型。时间和位置同时变化，不能保证走远一定修复。预加载后单独施工的 Dreamhouse 在房主上完整，另一个玩家首检也仅见 2 件皮肤类，全部缺少参数，短暂离开再返回的那次仍未恢复。

三组按原顺序复测时，房主和回存均为 36 / 36，旁观者的首次完整匹配为 0 / 36。旁观者离开前和返回后的两张快照相隔约 56 秒，返回后仍为 0 / 36，只有每组末两件带有目标皮肤类。第一次离开的路径还经过更远的位置，移动距离、等待和客户端资源状态并未各自独立控制。不能建议玩家靠走远等待来保证修复。

**专服限制仍未定论。** 本地另开一个 PIE 专服和一个无权威客户端，确认了 IsDedicatedServer，解决了初始背包同步并在客户端生成预览。两轮测试中，独立编辑器进程均在武器逻辑 `AShooterWeapon::StopAltFire` 发生栈溢出，包含一次使用游戏内置 Frontier 测试的放置操作。无专服完工样本，不把武器异常计为拒绝皮肤。未连接或修改正式服务器。保留可复核的单机与 Listen 测试代码，没有将会导致编辑器崩溃的专服输入路径接入工坊。

实测包在本机 `outputs/方舟工坊实测/模板锤联机对照`。逐件检查以 structureId 匹配房主和客户端，以唯一相对位置和建筑类匹配回存。重建报告的命令如下。

```powershell
python -B -X utf8 work/devkit/atelier_network_verify.py work/output/unified/rose1 --solo work/output/unified/rose3 --default-pgd work/output/unified/rose3 --warm --repeat work/output/unified/rose3 --out "outputs/方舟工坊实测/模板锤联机对照"
```

## 哪个对照能验证长情所说的专服限制

两人联机的房主端兼任客户端，可以观察远端操作和同步。即使在房主端或本机共享进程的双人 PIE 中成功，也要另测独立专服的外观加载、授权和准入。

1. 用同一版本、同一有权使用且已安装外观的账号，在单机及独立 PvE 专服分别测试。先记下专服的准入设置，逐件手动使用一次，确认来源外观本身可用。旁观客户端同样记录版本及安装状态。
2. 固定 12 块石地基的排列。分别用单一 Frontier、单一 Dreamhouse 花园地基和两套混合官皮。先测默认外观再测带 VRT 的款。两种建造路径各自从空地开始。正式版统一主题在正常发布、授权并准入后再参加，测试槽位 2 不能用来代替正式身份。
3. 比对原始文件、导入后类和 ID、完工菜单可选项、实际实体、旁观者画面、回存文件及重连后的外观。需要比较通用类时，优先使用同一玩家、同一结构分别由单机和专服原生回存的文件。
4. 只有当手动应用正常、单机同文件正常、服务端单一第三方系列失败且同条件官皮通过，才有证据把问题进一步定位到专服模板路径。若双方只在多系列或带参数时失败，应优先排查上表两种行为。若仅旁观者看不到，先检查客户端资源和外观同步。
