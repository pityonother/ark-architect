"""Explicit desktop snapshot inputs for the two delivered, local-only case studies.

No scanning user workspaces, general run folders, C++ build folders, or mods.
Missing case studies are optional. If an installed case is present, check its
manifest and the files needed to open that case before snapshotting it.
"""
import hashlib
import json
from pathlib import Path
import re
import zipfile


def journal(folder):
    for name in ('构件实录.html','placements.css','placements.js','placements.sqlite','按键与开关.csv',
                 '每锤记录.csv','组件与材质.csv','逐件实录.csv','licenses.txt'):
        yield folder/name
    base = folder/'data'
    text = (base/'index.js').read_text('utf-8').strip()
    prefix = 'window.recordingIndex='
    if not text.startswith(prefix) or not text.endswith(';'):
        raise ValueError('Unrecognized recording index')
    idx = json.loads(text[len(prefix):-1])
    yield base/'index.js'
    for i, run in enumerate(idx['runs']):
        if run['key']!=i:
            raise ValueError('Non-contiguous playback index')
        yield base/f'run{i}.js'
    if len(idx['runs'])>1:
        yield base/'comparisons.js'
    assets = sorted(f for f in base.iterdir() if re.fullmatch(r'[0-9a-f]{20}\.js', f.name))
    if len(assets)!=idx['models']:
        raise ValueError('Unexpected number of playback geometries')
    yield from assets


def case_studies(root):
    clock = root/'蒸汽朋克小屋施工实录'
    if (clock/'构件实录.html').is_file():
        yield from journal(clock)
        for stem in ('启动前','实时施工','小窗口','工坊完工回报','单件木门409','参数差异提示'):
            file = clock/(stem+'.png')
            if file.is_file():
                yield file
    rose = root/'绯蔷宫双锤研究'
    if not (rose/'绯蔷宫施工手册.html').is_file():
        return
    yield rose/'绯蔷宫施工手册.html'
    yield from journal(rose/'逐件核查')
    for stem in ('原稿窗墙366','两锤装饰箱1925','四锤半柱1516'):
        file = rose/'逐件核查'/(stem+'.png')
        if file.is_file():
            yield file
    for name in ('C++实测回放.json','七件轮盘另测.json','主楼优先完工分批.json','停工对照.json',
                 '加速复测.json','原版模板锤皮肤逻辑.html','原版模板锤皮肤逻辑.md','原版模板锤逐件追踪.html',
                 '原版皮肤对照.json','变体与蓝图下标.csv','变体与蓝图下标.json','墙366前后记录.json',
                 '多选优先级.json','完工菜单推演.html','实测蓝图适用矩阵.json','挂载与菜单读取.json',
                 '材料回退对照.json','模板字段汇总.json','玩家样本对照.json','皮肤适用表.csv',
                 '算法回放核对.json','编译版本与函数行号.json','辅助操作记录.json'):
        yield rose/'代码核对'/name
    for name in ('build-copy.csv','CMakeLists.txt','HammerLab.exe','main.cpp','placements.sqlite',
                 'README.md','Run.cmd','skin_flow.hpp','tests.cpp','回放核对.txt'):
        yield rose/'C++调试台'/name
    gallery = rose/'同机位对照'
    yield gallery/'绯蔷宫实景对照.html'
    for variant in ('before','garden','lighting','frame','masonry','five','wheel',
                    'cpp','nine','four','pairmax','project'):
        for pose in range(1,10):
            yield gallery/'对照照片'/f'{variant}-{pose:02}.png'
    for label in ('01－花廊优先两锤','02－花廊与灯饰两锤','03－五锤完整还原','04－石廊与花庭两锤',
                  '05－主楼优先两锤','07－八柱转向四锤','08－八柱转向两锤','菜单试件－17件'):
        short = '17件菜单小样' if label.startswith('菜单试件') else label.split('－')[1]
        archive = rose/('绯蔷宫－'+short+'.zip')
        yield archive
        with zipfile.ZipFile(archive) as z:
            for item in z.infolist():
                path = Path(item.filename)
                if (not re.fullmatch(r'(?:现场/)?[\w.+\-]+\.(?:template|png|html|txt|json|csv)',item.filename)
                        or item.file_size>16*1024**2):
                    raise ValueError('Unexpected construction package file')
                file = rose/label/path
                if file.resolve()!=file or hashlib.sha256(file.read_bytes()).digest()!=hashlib.sha256(z.read(item)).digest():
                    raise ValueError(f'Mismatched local construction file {short} / {path}')
                yield file
