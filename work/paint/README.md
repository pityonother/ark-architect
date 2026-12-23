# 染色和皮肤数据复核

本目录的运行时文件是 `paint.js`、`palette.json`、`regions.json` 和 `skins.json`。其余文件供本机复核或再生成。请在项目根目录执行以下命令。

```powershell
python -B work/paint/generate.py
node work/paint/skins.mjs
python -B work/paint/verify_masks.py
node --test work/paint/paint.test.mjs
```

前两项会重建本目录的 JSON。后两项只读现有样本和 DevKit。默认本机模板目录取自 Steam 的 ASA 安装位置，也可通过环境变量 `ARK_TEMPLATE_DIR` 指定。找不到该目录时本机样本测试会标记为跳过。所有测试均为离线数据核对，未启动编辑器或游戏。

## 颜色

- 本机 DevKit 101.4 的 `COREMEDIA_PrimalGameData_BP.MasterDyeList` 有 127 种染料。各条目读取对应物品的 `DyeColor` 线性 RGB 和本地化名称。色块使用 sRGB 近似显示。
- 本机编辑器公开符号中，`APrimalStructure::GetStructureColor` 的区域下标为 0 至 5，`GetStructureColorForID` 对正数 ID 采用下标 ID 减 1。模板内 0 代表该区域保留原色。未染色实例通常写作 `colors: []`，已染色实例写六个整数。
- `allowedSlots` 使用建筑蓝图和各层父类的 `AllowStructureColorSets`。边疆两类皮肤另取结构标签对应的 `ColorRegions`。区域数据缺失时 `paintMask` 返回 null，界面允许尝试六槽。各槽在模型上实际覆盖的面积由材质及贴图决定。
- `verify_masks.py` 跟踪七种 StructureKit 主材质的材质图，核对六个区域运算、遮罩 UV 和纹理 sRGB 标记。按红、绿、蓝、青、洋红、黄排列，遮罩公式依次为 `r-g-b`、`g-r-b`、`b-r-g`、`g*b-r`、`r*b-g`、`r*g-b`，分别截断到 0 至 1。玻璃主材质的遮罩为固定洋红，`Model BaseColor` 由第五区 Color4 参与计算。该结论只适用已核对的主材质。

## 皮肤

更换皮肤时，预设整体复制 `skin`、`skinId`、`skinVariant`、`skinData`。皮肤 ID 相同的记录仍可能携带不同参数。外部皮肤仅对样本出现过的建筑类提供相应预设。边疆和边疆玻璃另根据本机静态标签提供候选。附加内容授权、模组可用性和服务器规则仍需游戏中确认。

本次核对的 5 份 Wikily 模板含 4296 件，39 件有染色，3778 件带皮肤。使用序列化结果排除内容完全重复的记录后，本机另有 18 份、1969 件，其中 4 件带皮肤，均未染色。测试比较逐件清除再恢复后的字段及整体序列化结果。本机样本补充了一条透明玻璃与泰克双开门的匹配关系，未写入本机建筑布局和个人信息。
