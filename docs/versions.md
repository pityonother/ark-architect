# 版本、数据和恢复

## 本机与 GitHub 各保留什么

| 位置 | 用途 | 恢复方式 |
| --- | --- | --- |
| 私有仓库的 `main` 与版本标签 | 编辑器源码、提取器、测试、依赖锁定文件、操作说明 | 在新目录检出标签 |
| `outputs/ARK-Architect-V2/` 与 `local-data/libraries/` | Windows 桌面程序及配套资源索引和二进制包 | 从同版桌面快照一并恢复 |
| `local-data/desktop-workspace/` | 个人工程历史，独立于程序和资源 | 关闭桌面应用后另行备份整目录，重要工程请另存 |
| `outputs/ARK-Architect.html` | 可直接运行的离线主程序 | 从同版快照恢复 |
| `work/output/skins/` | 装饰箱数据、模组登记、简化模型、贴图和本地检查结果 | 使用本机资源刷新，或恢复该版本的必要构建输入 |
| `local-data/objects/`、`versions/` | 以 SHA-256 去重的本机构建输入与成品、版本清单 | 按清单校验并还原到全新目录 |
| `local-data/editor-history/` | 切换前的主程序 | 用 Chrome 或 Edge 单独打开旧版 |
| `local-data/projects/` | 通过 Archive 手动选中的 .arkwork 原文件 | 按工程名、时间和件数选取并导入 |

源码库使用允许列表。第三方模型、模组包、社区模板与图片、个人工程、可执行文件和运行缓存不进入 Git。浏览器草稿只保存在对应浏览器中。更换电脑或清理前先「存工程」。同一块盘上的快照只能帮助回退版本，不能防硬盘损坏。独立备份应复制整个 `local-data`，只复制清单无法恢复资源。

## 已建立的版本

- `baseline-offline` 保存接入本机皮肤库前的代码和对应应用。
- `v1.0.0` 保存首个皮肤库、装饰箱、试摆庭院和本机数据管理版本。该快照和基线快照可直接恢复成品，初始清单没有包含经 JS 模块引入的 5 份染色与放置数据。
- **`v1.0.1` 可完整恢复单页版**。修正清单遗漏，打包时统一文本换行。创建快照时会遍历前端模块依赖并检查新增的 JSON。清单记录源码提交、相对路径、文件大小、SHA-256 和皮肤覆盖统计。
- **`v2.0.0` 可配套恢复桌面程序和资源**。桌面版完整快照另含基础缩略图和原始构建输入。旧版 HTML 继续用 v1.0.1 恢复。个人草稿、收藏和历史版本不会进入程序发布快照。
- **`v2.0.1` 更新泰克屋檐与镜头预览**。界面和查看器采用新的发光遮罩，三张构件缩略图随资源库更新。与 2.0.0 使用同一个原生宿主。
- **`v2.0.2` 更新原生模板读取器**。支持游戏保存的皮肤数值与名称参数。沿用 2.0.1 资源包和原生宿主，保留过去的工作区。
- **`v2.1.0` 加入本机自动施工实测和双锤工程**。快照包含 `Projects` 本地精选、照片、原生模板和 `DevKit` 验证脚本。个人工作区的实测历史不进入发布快照。连接器、DevKit 和 Python 仍为本机工具。
- **`v2.1.1` 加入本机皮肤挂载与双锤变体对照**。保留挂载后的自动建造成品、逐件补应用结果和工坊预览的九个机位，共 27 张原图。
- **`v2.1.2` 加入分系列九锤施工**。快照带九锤原生文件、对位图、模型核对基准与 36 张对照原图。只采集安装目录索引中哈希相符的指定照片，不复制 DevKit 工程、模组或个人记录。校准后的网格随独立资源库成对保存。复原相同模型时请使用快照里的 `catalog.db` 和 `resources.pack`。

- **`v2.2.0` 加入五锤施工、独立世界加速和逐件查询**。桌面快照包含五锤原版施工包、52 组已核对的 Dreamhouse 变体索引、通用实录查看器和现场采集代码。本机快照还按清单单独保存 `outputs/方舟工坊实测/` 下的绯蔷宫和蒸汽朋克小屋实录，包括八柱转向稿、12 份记录、同机位照片、C++ 调试台源码和回放程序。恢复后可以直接打开 `构件实录.html` 或运行 `Run.cmd`。如需单步调试，请在恢复目录按 README 重新生成 Visual Studio 工程。这些案例无需随工坊启动加载。个人任务目录与单独挂载的模组均未收录。

## 桌面版

以下操作在仓库根目录执行。恢复结果位于 `local-data/restores/desktop-copy/`，目录内的程序通过相对路径找到同版资源。要恢复其他版本，替换版本号并另选空目录名。完整重建另需同一提交的源码和依赖。恢复目录内没有开发工具时请勿运行资源刷新。

```powershell
python -B tools/local_data.py verify v2.2.0
python -B tools/local_data.py verify v2.2.0 --live
python -B tools/local_data.py restore v2.2.0 desktop-copy --app-only
python -B tools/verify_desktop.py local-data/restores/desktop-copy/outputs/ARK-Architect-V2
```

发布新版本时，在确认源码提交与正式程序相符之后执行 `python -B tools/local_data.py snapshot <新版本> --profile desktop --rev <提交或标签>`。程序安装包不含用户作品。工作区历史保存于 SQLite，浏览器收藏另存于 WebView2 用户目录。用「存工程」另外备份重要设计。详见 [桌面版快速入门](desktop.md)。

## 单页版查看和恢复

在项目根目录运行。恢复目标是 `local-data/restores/` 下的新目录，若已存在会停止，原程序和工程不会被覆盖。

```powershell
python -B tools/local_data.py list
python -B tools/local_data.py verify v1.0.1
python -B tools/local_data.py verify v1.0.1 --live
python -B tools/local_data.py restore v1.0.1 preview-copy --app-only
python -B tools/local_data.py restore v1.0.1 build-copy
```

`--app-only` 只恢复成品和两个浏览器入口。完整恢复会把可复现离线构建的输入写入 `work/`，不含模组原件、源码、依赖目录或个人工程。可在完整恢复目录中解包同版本的源码并执行以下命令。恢复目录应保持本机私有。

```powershell
git archive --format=zip -o local-data/v1.0.1-code.zip v1.0.1
Expand-Archive -LiteralPath local-data/v1.0.1-code.zip -DestinationPath local-data/restores/build-copy
Set-Location local-data/restores/build-copy/work
npm.cmd ci
npm.cmd ci --prefix ./mesh
python -B skins/rebuild.py --from-catalog --browser-test --install
```

若只克隆私有仓库，仍需在本机准备相应的构建输入。版本快照的用途是重建该版离线程序，不包含历史分析脚本可能需要的全部临时数据。

## 更新与发布

设备参考环境为 Windows、Python 3.13、Node.js 24、.NET SDK 10、本机 Chrome 和 Edge。安装 Python 依赖可用 `python -m pip install -r work/requirements-skins.txt`。依赖安装只需在准备开发环境时执行。完整刷新需要本机 DevKit、Steam ASA 安装和已有的建筑、地形及示例库缓存。可用环境变量 `ASA_DEVKIT` 指定 DevKit 根目录，`ASA_STUDIO_GAME` 指定游戏的 ShooterGame 目录。

```powershell
Set-Location work
python -B skins/rebuild.py --browser-test --install
python -B test_skin_editor.py
$env:ARK_CHANNEL = 'msedge'
python -B test_skin_editor.py
Remove-Item Env:ARK_CHANNEL
python -B test_skin_cards.py --scope building
node --test --test-concurrency=2 (git ls-files '*.test.js' '*.test.mjs')
Set-Location ..
python -B tools/test_project_history.py
```

完整刷新只读本机可访问的静态数据，跳过受保护或无法读取的资源。更新程序先在候选文件上做检查，再切换主 HTML。提交前检查 `git status` 和 `git diff --cached --stat`，只添加明确需要的文件。发布时使用未占用的版本号，提交源码并打标签，为同一个标签创建本机快照，再将提交和标签推送到私有仓库。例如下一次以 `v1.0.2` 发布时，提交后可运行以下命令。

```powershell
git tag -a v1.0.2 -m "ARK Architect v1.0.2"
python -B tools/local_data.py snapshot v1.0.2 --rev v1.0.2
python -B tools/local_data.py verify v1.0.2 --live
git push --atomic origin main refs/tags/v1.0.2
```

归档工程可以双击 `outputs/SkinStudio/Archive.cmd`，也可运行 `python -B tools/project_history.py "工程文件的路径.arkwork"`。归档器逐字节保留文件，不改模板或游戏存档。
