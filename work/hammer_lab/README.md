# HammerLab 源码和调试

此目录的可编辑 C++20 程序用于解释 ARK DevKit 5.8.3 的两个套皮肤阶段。依据本机调试行号、蓝图、编译产物和单机实际记录独立编写。没有开发商的 C++ 正文，不链接游戏库，不加载模组，不写游戏文件。它接受已经建好的顺序，不预测建造能否成功。

## 从一面窗开始

本机交付目录里可直接双击 Run.cmd。也可在 PowerShell 进入此目录逐条运行。

```powershell
.\HammerLab.exe placements.sqlite --run source --trace 366
.\HammerLab.exe placements.sqlite --run hall --trace 366
.\HammerLab.exe placements.sqlite --run five --trace 366
.\HammerLab.exe placements.sqlite --run fiveapp --trace 824
.\HammerLab.exe placements.sqlite --run nine --trace 824
.\HammerLab.exe placements.sqlite --run source --all --trace 366
.\HammerLab.exe placements.sqlite --run source --policy build-copy --csv my-copy.csv
```

默认沿用每一锤按下按钮时的开关和完工菜单。程序只读数据库，拒绝缺失实测顺序、实体、按锤次序或判定矩阵的记录。输出 CSV 要求新文件名。外观对照只统计皮肤类、模组和系列 ID、参数，不给几何模型打分。请在构件实录里看现场模型。us 计的是本机回放循环的微秒数，包含本轮文本输出准备，不含编辑器和数据库启动。

| 参数 | 可选值及作用 |
| --- | --- |
| --run | source 原始双锤，hall 主楼优先，frame 石廊与花庭，five 完整五锤，hall8 主楼优先加速复测，fiveapp 工坊五锤复测，nine 分层九锤，four 八柱转向四锤，pairmax 八柱转向两锤 |
| --trace | 工坊中的编号，从 0 开始。每行的 hammer 从 1 开始，built 是锤内实际建造下标，从 0 开始 |
| --path | recorded 用记录的开关，build 假定全程开启，menu 假定全程关闭并在完成时选皮肤 |
| --policy | stock 回放实测规则，build-copy 施工时复制完整参数，per-entry 逐件解析模板候选，both 同时试两项 |
| --choices | 可选的独立菜单项优先级，如 48117,48115,48121。该实验只作推算，不会为角色新增任何菜单选项 |
| --all | 一次列出三种操作和四种逻辑的 12 个组合。只有 recorded + stock 是原生记录对照 |
| --csv | 保存逐件结果，保留计算值和实际值两列。目标为一行一个 VRT 时显示简写；算法本身复制完整字段 |

- target 指预测与作者目标一致的有皮肤件数。bare_changed 单独统计无皮肤件。
- agrees_before 和 agrees_final 核对预测与实测的施工、完工结果。新方案故意改变结果时，这两个数字可以降低。原生核对不一致返回码为 3，输入有问题返回码为 2。
- empty 表示系列已写入而参数数组为空。bare 表示没有皮肤。skip-skinned 表示完工阶段跳过已有皮肤的构件。menu 表示从菜单拿到皮肤，参数取自本件。

## 预测与实测的分界

`--policy build-copy` 模拟按条目把完整参数传给施工路径。`--csv` 输出的是逐件预测，修改它不会改变游戏里的模板。需要另测时，工坊的 `work/devkit/copy_policy.py` 校验输入与原稿，`copy_policy_pie.py` 仅在独立编辑器中核对实际放下的实体并另行应用。实录中的 `cpp` 代表这次辅助实验，`wheel` 代表在完成之后逐档切换，`caps` 代表未建完的半柱试验。三者都不进入原生施工的回放统计。

## 单步调试

直接打开本机生成的 VS/HammerLab.slnx，选 Debug 和 x64。启动项目为 HammerLab。临时文件夹中的工程若复制到其他位置，需要在新位置重新生成。

1. 在 skin_flow.hpp 的 atPlacement 内对返回的那一行设置条件断点 `e.id == 366`。查看 e.requested.data 和 policy.buildCopy。
2. 在 atCompletion 内的候选解析处查看 slots[j]。使用 `--run source --path menu --trace 366`。追踪 slot 首次解析和处理 #366 时的值。将参数增加 `--policy per-entry` 后再比较。
3. 两种路径都先按锤内实际下标遍历。press 变化不清空已经建造的实体。站位、碰撞和所有权检查由原引擎完成。本程序只接受已确认适用的输入。

重新生成工程时使用 Visual Studio 的 CMake 或开发者命令提示符。Windows 版链接系统提供的 WinSQLite3。

```powershell
cmake -S . -B VS -G "Visual Studio 18 2026" -A x64
cmake --build VS --config Debug
ctest --test-dir VS -C Debug --output-on-failure
cmake --build VS --config Release
ctest --test-dir VS -C Release --output-on-failure
```

实测数据库、调试文件和程序在本机交付。仓库只保留独立源码、测试和文档。该模型没有把开发商的二进制或调试符号放入交付包。
