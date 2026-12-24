# 构件实录

打开「作品与实测 → 绯蔷宫 · 施工记录 → 构件实录」可浏览随本机保存的多次试验。其他工程在「DevKit 实测」点启动后显示本批最后一件。结束后点「查看本次构件实录」。从文件夹单独打开 `构件实录.html` 也可以，旁边的 `data`、JS 和 CSS 文件要一起保留。

## 从一扇窗核对

1. 切到「原始两锤 · 施工套皮肤」，搜 `#366`，查看同一件窗墙。按文件、上传、建造三个顺序分别排序，观察它在列表里的位置。编号和下标从 0 开始，锤次、全楼顺位从 1 开始。本件在第一锤的三个下标为 366、686、678，即第 679 个落成。
2. 在「模板目标」与「首次读到」之间，对比 48117 系列、目标参数 `VRT^59` 和网格 `DH_Wall1`。展开「蓝图下标 58」查看墙体表中的前后两款。点跨版本对照，点击五锤或 C++ 辅助实验。两者完工后的可见网格均为 `DH_PalladianWindow3` 与 `DH_Window8`，达到它们的操作不同。也可以按 `VRT^59`、模型名或 `顺位679 蓝图58` 搜索。
3. 选第 1 锤，按实际建造顺序播放。点任一件或按方向键暂停、前后查看。切到位置图确认在建筑中的位置和朝向。使用复制记录，可取回该件的原始字段、组件、材质和变换。
4. 查半柱试验的 `#1516` 可看到未能放置的记录。此件没有现场模型。完工菜单未执行的已建件标为「已建 · 未完工」，没开始的分段不计作失败。

## 顺序和关联

- 每锤模板文件里的位置是 `file_idx`。游戏接收后会重排，得到 `upload_idx`。实际施工顺序取自游戏的 `BuiltIndices`。一次读取可能出现多件，使用数组内的先后，时间仅标记这次观察。按键、停建和再启动另记。
- 本轮自动施工使用 `BuiltStructures[上传下标]` 关联真实实体。再次核对实体 ID、建筑类、坐标和旋转。旧记录若只具备建筑类与位姿，对应 `class+pose`。没有读到的下标留空，不能把文件顺序或实体名后缀补成施工顺序。
- `skinVariant` 在这组 Dreamhouse 建筑上对应**系列**。如 `48117` 是该窗所属系列。具体外形由同件 `skinData.stringParams` 里的 `VRT^59` 指定。保留完整数组、建筑本体的样式与翻转。皮肤系列相同、变体相同、模型相同和姿态相同分别核对。
- `x,y,z` 为当前锤模板局部位置，`target_x/y/z` 为本次预期位置，`wx,wy,wz` 为实体世界位置，`rx,ry,rz` 为相对首锤原点的位置。当前实测只允许零旋转的锤原点。单位为厘米。建筑的角度顺序为 Roll、Pitch、Yaw，单位为度。组件的 `local` 与 `world` 是实际相对和世界变换。
- 录制批次时优先存实体和模型名，待每锤结束再采集组件、材质和变换。三维模型按完整路径从工坊本机资源库取出，只保存本次出现的简化几何，显示单件时才加载。报告内的模型与姿态取自现场组件记录，色彩为示意。实际材质和光照请看同机位实景。通用任务默认显示位置图。切到「模型」看单件，有补应用记录时可与原生施工对照。缺少展示网格时仍可查路径。
- 实录里的 `native` 记录原生建造及原生完工菜单。额外的 `menu`、`wheel` 与 `cpp` 分别记录独立补应用、逐档轮盘和按 C++ 预测辅助应用。后面三项不能随模板执行。未做独立目标模型核对时只给参数结论，缺少现场字段时保留空值。

## 查询

每次运行的文件夹有 `placements.sqlite`、逐件实录、组件与材质、每锤记录、按键与开关四份 CSV。下列命令从仓库根目录运行。将 `$run` 替换成「记录目录」里的实际任务文件夹，即可在施工期间查询。首次放置前没有输出。

```powershell
$db = "outputs/方舟工坊实测/绯蔷宫双锤研究/逐件核查"
python -B -X utf8 work/devkit/placement_log.py $db --id 366
python -B -X utf8 work/devkit/placement_log.py $db --run source --stage 1 --built 678
python -B -X utf8 work/devkit/placement_log.py $db --run five --model PalladianWindow
python -B -X utf8 work/devkit/placement_log.py $db --run hall --errors --limit 8
python -B -X utf8 work/devkit/placement_log.py $run --live --stage 1 --vrt "VRT^59"
```

按原稿编号比较多个版本。使用只读连接。原始数据在 SQLite，CSV 兼容电子表格打开，对可能被解释为公式的文本增加保护。

```sql
SELECT run, stage, id, file_idx, upload_idx, built_idx, press,
       wx, wy, wz, wr, wp, wh, series, vrt, spawn_vrt,
       blueprint_idx, blueprint_label, actual_series, actual_vrt, actual_model, status
FROM placement WHERE id=366 ORDER BY run;

SELECT run, status, COUNT(*) AS pieces
FROM placement GROUP BY run, status;

SELECT p.run, p.id, m.component, m.asset, m.materials, m.local, m.world
FROM placement p JOIN mesh m USING(run,id)
WHERE p.id=366 AND p.run='five';
```

`run` 表记录实验类型、引擎、规则和耗时，`stage` 记录模板指纹、原点、定时与菜单，`press` 保存每次启动的设置，`placement` 保存每件原稿与实体，`mesh` 保存每个组件。`eligibility` 使用另行采集的蓝图适用矩阵，`replay` 仅选择原生且完成的自动施工，供 [HammerLab](../work/hammer_lab/README.md) 回放。结构和参数只读核验，未测试正式服务器重登。
