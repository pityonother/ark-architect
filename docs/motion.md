# 2.0.1 屋檐与镜头实测

在原安装目录重新打开桌面版，点「工作区」可看到客户端版本。按 L 打开材质与光照。选择「优先流畅」适合高分辨率或远程操作，选择「完整画质」可以在拖动时逐块检查贴图。状态提示能关闭。

## 边缘泰克坡顶

样本 #2054 山坡双层住宅共 390 件。将副本换为泰克后，外缘含 42 块半尺寸斜屋顶。旧版把 CCOT 的 Alpha 当作稀疏发光图，结果在半尺寸坡顶和窗框两组贴图上，绝大部分金属面也在发光。在本机 DevKit 101.4 中，普通与倒置小坡顶共用 MI_Tek_RoofQuarter_Inv。在相同机位关掉泰克发光，亮带消失，几何和反射仍在。

修复只作用于 T_Tek_RoofQuarter_Inv_A_CCOT 和 T_Tek_WallWindowframe_A_CCOT 对应的泰克材质。使用原分色遮罩的第 5 区限制发光，保留颜色覆盖、金属度、粗糙度、法线和网格。这个预览是通过贴图分布和实际渲染选取的近似，未声称与游戏着色器逐像素一致。原始提取结果与模板锤内容没有改写。

- 全库按 SHA-256 去重后共 2,198 份模板。9 种泰克坡顶中有 2 种使用相关贴图。原始文件里 26 个作品的 31 份模板含 1,523 块，按现有换泰克规则推演后 298 个作品的 312 份模板含 13,637 块。两列口径有重叠。实际可见数量还取决于遮挡和皮肤。
- 同机位对比 #2054 的展厅、日光和夜景，分开测发光 100% 与 0%。另用 #1082 Halfmoon Hold v1 和 #1141 饼干的现代别墅3 的基础构件版验证普通和倒置坡顶。对每栋建筑，两个版本读回的模板内容相等。
- 重新生成 731 个构件预览，只有 2 个半尺寸屋顶和 1 个泰克窗框的缩略图变化。开发机上另有 #2054 的独立展示页，已在离线 Edge 验证 390 件、四个相机视角、屋顶显示和剖切。

## 拖动与资源

WPF 宿主沿用 2.0.0。独立 WebView2 环境使用 RTX 4070 Ti、D3D11 和 DPR 1。测试先打开 #2054、换为泰克，等当前光照与贴图准备好。两种分辨率、两个版本、展厅与日光各 3 轮，每轮按动画帧发送相同的 150 步镜头轨迹。不同版本分开启动。24 轮中的应用资源请求和新增读取均为 0。每帧约 53.4 万个三角面，展厅 33 次、日光 34 次绘制调用。

| 窗口 | 旧版视口宽度 | 2.0.1 拖动宽度 | 停下宽度 | 预计绘制像素减少 | 帧率中位数，旧版 / 新版 | 同步读回等待，旧版 / 新版 |
|---|---:|---:|---:|---:|---:|---:|
| 2560 × 1360 | 2021 | 1534 | 2021 | 42.4% | 180 / 180 | 2.05 / 1.90 毫秒 |
| 3840 × 2080 | 3301 | 1650 | 3301 | 75.0% | 180 / 180 | 2.85 / 1.95 毫秒 |

宽高按相同比例变化，像素减少按宽度比的平方估算。帧率舍弃最初 12 个间隔，取每个窗口 6 轮的中位数。每帧强制读回 1 个像素以观察图形管线的同步等待，读回时间包含同步开销，不能当成每帧的 GPU 时间。测试接近本机刷新率上限，无法从这里推算远程帧率提升。远程端的编码、接收、显示延迟和网络未测。

另在 1680 × 1120 窗口将展厅与日光预热后连续互切 10 次。计时到光照切换、贴图队列归零后再过两帧，中位数从 72.35 毫秒降到 9.40 毫秒。新版缓存三种环境，展厅与日光切换时复用构件。首次生成环境仍需时间。对冷读的额外测试在独立配置中人为暂缓首次日光资源读取，验证了「正在准备」「正在生成日光环境」与「资源就绪」的顺序。该延迟没有计入实测。

移动时按需调整绘图缓冲区，停下后回到原比例。低分辨率移动时暂时省略夜景辉光。场景、鼠标拾取、模板和静止画质不跟随缩放改变。在 1141 × 1030 视口内的流畅档将绘制宽度缩到 764，拖动中触发保存，下载的 PNG 为 1141 × 1030。

## 本机复测

完整开发机需要已安装的 2.0.1、还原到 local-data/restores/v2.0.0-verified 的基线和本机资源。执行下列 PowerShell 命令。测试使用独立的临时工作区，无需进入游戏。

~~~powershell
python -B tools/verify_desktop.py outputs/ARK-Architect-V2 --v1 outputs/ARK-Architect.html --save work/output/desktop/resource-201.json
Push-Location work
node --test desktop/viewport.test.js
node desktop/tek_audit.mjs
Pop-Location
python -B work/desktop/motion_status_test.py
python -B work/desktop/eaves_test.py
python -B work/desktop/tek_examples.py
foreach ($screen in 'standard','large') {
    $shape = if ($screen -eq 'standard') { @(2560,1360) } else { @(3840,2080) }
    foreach ($version in '200','201') {
        $base = if ($version -eq '200') { 'local-data/restores/v2.0.0-verified' } else { '.' }
        $env:ARK_V2_EXE = (Resolve-Path -LiteralPath "$base/outputs/ARK-Architect-V2/ARK Architect.exe").Path
        python -B work/desktop/orbit_test.py --name "installed-$screen-$version" --frames 150 --trials 3 --width $shape[0] --height $shape[1] --readback
    }
}
python -B tools/motion_review.py
python -B work/desktop/motion_report_test.py
~~~

本机文件 outputs/V2-Review/泰克屋檐与镜头.html 读取同目录 motion 文件夹。GTP 分段、地形、皮肤编辑、示例库、施工和模板锤导出沿用原有桌面测试。游戏实机、服务器和远程接收端均未测试。
