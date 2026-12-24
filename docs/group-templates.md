# 长情群分享

打开工坊的「示例库」，点左侧「长情群分享」。这个分类仅说明分享渠道，卡片仍显示模板作者字段。可以按模板名、原始文件名、作者、模组编号、内置包名或「装饰箱」搜索。点击分类时会清空上次筛选，按构件数从多到少显示。

「保留原始搭配和皮肤记录」默认勾选。打开编辑和叠加时会保留混合材质、原始顺序及皮肤参数。关闭后沿用基础建筑的换材流程。「保存原件」始终导出原版 `.template` 文件。Wikily 的示例继续使用原有选项和 JSON 原件。

卡片使用工坊生成的本机渲染图。右侧「模型匹配」统计基础构件，「皮肤预览匹配」统计本机皮肤库能解析的外观。缺少皮肤时仍可查看建筑骨架和装饰箱位置。模板锤如何使用这些字段需要另外做游戏测试。

在示例库搜「BSE」可查看含缩放、旋转或翻转记录的模板。搜「待补皮肤」可定位缺少外观的模板。打开作品并取消选择，在右侧展开「按皮肤定位」，点击一组可查看其中一件的模组、系列、变体和原始字符串。切换「查看原建筑与箱体」可对照这些外观实际附着在哪个构件上。「放置同款」保留同一装饰箱的皮肤参数和染色。

如果模板记录了通用皮肤路径，工坊仅在模组、系列能唯一定位，且宿主类型匹配时显示皮肤。移除皮肤后残留的字符串照原样保存，不计入有皮肤的构件。不同模组的变体编号和预览限制见[皮肤参数说明](skin-parameters.md)。

## 补全版与原件

在「示例库」左侧选「皮肤补全」。卡片可返回作者原件，也可查看提供外观的模板。勾选保留皮肤后打开副本，选择具体构件，展开「皮肤材质与贴图」可检查法线、遮蔽、金属度、粗糙度和不透明度。改动只作用于当前编辑的工程。

| 副本 | 补全依据 | 保留内容 |
| --- | --- | --- |
| 灯笼廊桥的三段灯架 | 将 `+1` 旋转 180°，分别平移至三个灯架区间。对应的 24 盏泰克灯沿用系列 115、变体 3 和 1.5 倍缩放 | 保留 `++1` 原有 6 件皮肤和全部 64 件构件。文件只含顶部灯架 |
| 哨塔 | 将独立塔对到 `00099` 的中央塔，逐件检查类别、位置、旋转、翻转和建筑变体。183 件全部对应 | 133 件复制皮肤字段，其余 50 件保持基础外观 |

两份副本在 `local-data/collections/changqing-restored`，独立的模板锤文件和对位明细在 `outputs/方舟工坊实测/长情群分享/皮肤补全`。脚本遇到重复候选、已带外观的目标、来源文件变化或回读失败会停止。此写入器只覆盖已核对的原始格式，游戏内的自动施工和服务器皮肤应用仍需单独测试。

风车参考配色根据视频的明暗关系选择 DevKit 染料。它单独输出到同级的「原片参考配色」目录，不写入两个补全卡片。原件未记录这些染料。

### 复现预览

以下命令使用已经建立的本机资源库、DevKit、原始模板和本机核对记录。海洋平台脚本只生成展示网格与材质，不修改放置规则。重建工坊前，可按需运行下列命令。

```powershell
python -B work/mesh/ocean_platform.py
python -B tools/group_templates.py --restore-skins
node tools/windmill_reference.mjs
python -B tools/desktop_build.py --reuse-host --install
python -B tools/group_templates.py --verify-restored
```

常规复拍使用 `work/output/video-check/workshop` 中的旧截图和两份相机记录。原片机位依据视频估计，未取得作者相机参数。对照页还需要本机的 `work/output/video-check/surface-cues.json`，其中保存时间点、观察记录和匹配状态。截图只记录工坊画面，原片按需通过 B 站播放器打开。

```powershell
$exe = "outputs/ARK-Architect-V2/ARK Architect.exe"
$wind = "outputs/方舟工坊实测/长情群分享/原片参考配色/风车木屋-参考配色.template"
python -B tools/review_surfaces.py --exe $exe --dest work/output/mat-pass/verified --windmill $wind
python -B tools/review_surfaces.py --exe $exe --dest work/output/mat-pass/verifiedViews --windmill $wind --framing-only
python -B tools/group_surfaces.py verified verifiedViews
```

## 本机数据与重建

原件、用于编辑的 JSON 和预览 JPEG 保存在 `local-data/collections/changqing`。每个原件按 SHA-256 命名，重复内容只显示一个卡片，原文件名均记在 `index.json`。打包时校验这三份文件的摘要，并将从原件解码的完整记录与 JSON 对照。构建脚本会合并本机合集与 Wikily 索引，不改动 Wikily 来源。缺少合集目录时按原流程构建。

已有合集时，工坊正常刷新资源库会保留它。需要从同一存档重建时，在已安装工坊、具备项目构建依赖的机器上运行以下步骤。请将路径换成实际压缩包路径。

```powershell
python -B -X utf8 tools/group_templates.py "C:\path\to\Downloads.zip"
python -B -X utf8 tools/desktop_build.py --reuse-host --install
python -B -X utf8 tools/group_templates.py --verify
```

导入只接受原版模板文件，不会按压缩包内的路径解压。检测到本机目录与输入存档不同时会保留现有合集并停止。验证使用工坊的隔离测试目录，逐张点击卡片，读取编辑区回存的全部记录，并将「保存原件」下载的字节摘要与输入逐一对比。清单与截图保存在 `outputs/方舟工坊实测/长情群分享`。上述本机数据和用户压缩包均不需要加入 Git。

## 更新模组后复查

资源扫描优先使用游戏安装目录。仅供预览的本地包可放在 `local-data/curseforge/83374/<模组编号>_<文件编号>/<插件名>/`，该目录保留插件描述和原始内容结构。工坊不会运行模组代码。刷新时会用候选程序重新生成整套封面，通过检查后再切换本机版本。

```powershell
python -B -X utf8 tools/desktop_build.py --refresh --reuse-host --install
python -B -X utf8 tools/group_templates.py --verify
node tools/check_group_looks.mjs --strict --report final
python -B -X utf8 work/desktop/hammer_roundtrip.py local-data/collections/changqing --exact-bytes
```

逐件记录位于 `work/output/changqing/audit/final/`。其中 `pieces.csv` 含构件序号与参数，`effects.csv` 列出缩放、翻转和透明度，`exceptions.csv` 单列异常。若本机已保留初始基准和旧程序，可用下列命令重新生成同机位对照。对照展示两版工坊的渲染差别，不能用于判定正式游戏的服务器行为。

```powershell
python -B -X utf8 tools/group_compare.py --before "work/output/changqing/publish/ARK Architect.exe" --audit work/output/changqing/audit/final/summary.json
```
