# 版本、数据和恢复

## 本机与 GitHub 各保留什么

| 位置 | 用途 | 恢复方式 |
| --- | --- | --- |
| 私有仓库的 `main` 与版本标签 | 编辑器源码、提取器、测试、依赖锁定文件、操作说明 | 在新目录检出标签 |
| `outputs/ARK-Architect.html` | 可直接运行的离线主程序 | 从同版快照恢复 |
| `work/output/skins/` | 装饰箱数据、模组登记、简化模型、贴图和本地检查结果 | 使用本机资源刷新，或恢复该版本的必要构建输入 |
| `local-data/objects/`、`versions/` | 以 SHA-256 去重的本机构建输入与成品、版本清单 | 按清单校验并还原到全新目录 |
| `local-data/editor-history/` | 切换前的主程序 | 用 Chrome 或 Edge 单独打开旧版 |
| `local-data/projects/` | 通过 Archive 手动选中的 .arkwork 原文件 | 按工程名、时间和件数选取并导入 |

源码库使用允许列表。第三方模型、模组包、社区模板与图片、个人工程、可执行文件和运行缓存不进入 Git。浏览器草稿只保存在对应浏览器中。更换电脑或清理前先「存工程」。同一块盘上的快照只能帮助回退版本，不能防硬盘损坏。独立备份应复制整个 `local-data`，只复制清单无法恢复资源。

## 已建立的版本

- `baseline-offline` 保存接入本机皮肤库前的代码和对应应用。
- `v1.0.0` 保存首个皮肤库、装饰箱、试摆庭院和本机数据管理版本。该快照和基线快照可直接恢复成品，初始清单没有包含经 JS 模块引入的 5 份染色与放置数据。
- **`v1.0.1` 推荐用于完整恢复**。修正清单遗漏，打包时统一文本换行。创建快照时会遍历前端模块依赖并检查新增的 JSON。清单记录源码提交、相对路径、文件大小、SHA-256 和皮肤覆盖统计。

## 查看和恢复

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
