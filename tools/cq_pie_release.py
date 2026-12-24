"""Check DevKit captures and make a portable copy with the original screenshots."""

import json
import hashlib
import csv
from io import StringIO
from urllib.parse import unquote
from zipfile import ZipFile, ZIP_STORED, ZIP_DEFLATED
from cq_pie_gallery import SOURCE, DEST, ORDER, build, read, write_atomic

BASE = SOURCE.parent


def write(name, data):
    path = DEST / name
    if (
        path.is_file()
        and path.read_bytes() != data
        and path.suffix in (".template", ".json")
    ):
        raise ValueError("Keep existing file " + str(path))
    write_atomic(path, data)
    return path


def main():
    album = build(SOURCE, DEST, True, True)
    output = [DEST / "index.html"]
    stats = StringIO()
    export = csv.writer(stats)
    photos = StringIO()
    check = csv.writer(photos)
    check.writerow(
        [
            "建筑",
            "序号",
            "机位",
            "类型",
            "应显示实体",
            "截图前后通过可见性检查",
            "原图",
            "SHA256",
        ]
    )
    geometry = read(BASE / "geometry.json")
    assert not geometry["pending"]
    summary = geometry["counts"]
    assert summary["visible"] == summary["matchedComponents"] == summary["expected"]
    assert (
        summary["elvenWalls"] == summary["elvenTargetMatch"] == 72
        and summary["wallGapsOver5cm"] == 0
    )
    assert summary["bse"] == summary["bseOK"] == 145
    assert summary["poseOK"] == summary["skinned"]
    unique = set()
    export.writerow(
        [
            "编号",
            "工坊设计",
            "实体数",
            "套皮数",
            "基础外观",
            "BSE 数",
            "位置核对",
            "朝向核对",
            "翻转核对",
            "染区编号核对",
            "皮肤系列核对",
            "变体核对",
            "网格核对",
            "照片",
        ]
    )
    count = skin = transforms = images = 0
    manifest = read(
        BASE.parents[2] / "local-data/collections/changqing-design/index.json"
    )
    refs = BASE.parents[2] / "local-data/collections/changqing-design"
    joined = read(BASE / "boss-audit.json")
    assert (
        joined["count"] == 1356 and joined["common"] == 1263 and joined["extra"] == 93
    )
    angles = read(BASE / "angles.json")
    for i in ORDER:
        g = next(v for v in album if int(v["id"]) == i)
        ref = manifest["items"][i - 1]
        raw = (refs / (ref["native"] + ".json")).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == ref["hash"]
        source = json.loads(raw)
        name = f"{i:02}"
        path = BASE / "audit" / (name + ".json")
        audit = read(path)
        scene = next(s for s in geometry["scenes"] if s["id"] == i)
        assert (
            hashlib.sha256(path.read_bytes()).hexdigest() == scene["sha256"][0]
            and not scene["exceptions"]
        )
        m = audit["meta"]
        assert (
            len(audit["entries"])
            == m["actors"]
            == m["n"]
            == g["count"]
            == len(source["entries"])
        )
        assert len(g["shots"]) >= 5
        n = m["n"]
        c = m["counts"]
        assert all(
            c[x] == n
            for x in [
                "actor",
                "position",
                "angle",
                "flipped",
                "colors",
                "skin",
                "vrt",
                "visible",
                "model",
            ]
        ), (i, c)
        bse = 0
        for j, (e, r) in enumerate(zip(source["entries"], audit["entries"])):
            assert r["index"] == j and e["structure"] == r["actual"]["cl"]
            assert r["skinId"] == e["skinId"] and r["skinVariant"] == e["skinVariant"]
            bse += int(any(v.startswith("BSE^") for v in e["skinData"]["stringParams"]))
        assert len(g["shots"]) == len(list((SOURCE / name).glob("*.png")))
        files = [DEST / unquote(s["src"]) for s in g["shots"]]
        metadata = [read(SOURCE / name / (f.stem + ".json")) for f in files]
        assert all(
            v["width"] == 2228 and v["height"] == 1213 and v["n"] == n for v in metadata
        )
        assert len(metadata) == len(angles[name])
        assert {a["name"] for a in angles[name]} == {v["name"] for v in metadata}
        for j, (f, v) in enumerate(zip(files, metadata), 1):
            cut = "cutHeight" in v
            assert not cut or i == 8 and v["name"] in ("08-dial", "08-slice")
            expected = (
                sum(e["loc"]["z"] <= v["cutHeight"] for e in source["entries"])
                if cut
                else n
            )
            assert v["shown"] == expected and v["origin"] == m["origin"]
            digest = hashlib.sha256(f.read_bytes()).hexdigest()
            assert digest not in unique
            unique.add(digest)
            check.writerow(
                [
                    m["name"],
                    j,
                    v["caption"],
                    "剖视" if cut else "完整场景",
                    expected,
                    v["shown"],
                    f.name,
                    digest,
                ]
            )
        output += files
        count += n
        skin += m["skins"]
        transforms += bse
        images += len(files)
        export.writerow(
            [
                name,
                m["name"],
                n,
                m["skins"],
                n - m["skins"],
                bse,
                c["position"],
                c["angle"],
                c["flipped"],
                c["colors"],
                c["skin"],
                c["vrt"],
                c["model"],
                len(files),
            ]
        )
    assert (count, skin, transforms) == (16731, 16697, 145)
    export.writerow(
        ["", "合计", count, skin, count - skin, transforms, *[""] * 7, images]
    )
    assert summary["entries"] == count and summary["skinned"] == skin
    output.append(write("逐镜核对.csv", photos.getvalue().encode("utf-8-sig")))
    output.append(write("组件核对.json", (BASE / "geometry.json").read_bytes()))
    output.append(write("逐栋核对.csv", stats.getvalue().encode("utf-8-sig")))
    for key, ext in [("native", "template"), ("json", "json")]:
        content = (BASE / ("boss." + ext)).read_bytes()
        assert hashlib.sha256(content).hexdigest() == joined[key]
        output.append(write("赤羽曜轮-合一." + ext, content))
    output.append(write("BOSS台对位.json", (BASE / "boss-audit.json").read_bytes()))
    notes = f"""方舟建筑工坊 · DevKit 实景漫游

双击 index.html。上下键切换场景，左右键切换机位，F 全屏，Esc 返回。空格切换自动播放，每张停留 6 秒。
15 组共 {images} 张 DevKit 5.8.3 单机实景图，原始分辨率 2228 × 1213。

在 TestMapArea 临时摄影场景内按模板坐标生成 {count:,} 件建筑实体，按统一主题和变体编号对其中 {skin:,} 件自动套皮。33 面温室墙和一座海洋平台保持基础外观。为展示建筑，使用中性展台、摄影光照和单独的剖视镜头。未在官服测试自动施工、放置条件或模组许可。变体和染色字段相同不保证所有动态材质、特效和透明度相同。

自动套皮先选统一主题，再应用变体和 BSE。{summary["matchedComponents"]:,} 个可见皮肤组件核对了模型、局部位置、旋转和缩放，包含 {summary["bseOK"]} 件带额外参数的构件。{summary["elvenTargetMatch"]} 面精灵高墙使用统一主题的根节点修正偏移。全部普通镜头均在截图前后检查游戏中的隐藏状态。这项检查不会排除透视遮挡、剔除或背面材质差异。

额外保留了工坊与 DevKit 的差异记录。{summary["workshopFlipDiff"]} 件翻转构件的局部变换与工坊整组镜像方式有差别，照片以 DevKit 为准。部分动态材质仅能比对名字，部分灯光粒子未能在测试地图启动。

中文 BOSS 台的两份设计沿高度方向相差 487.5 厘米。小版所有 1263 件均有对应项，大版增加 93 件，合一为 1356 件。英文竞技场独立保留。随附的合一模板与 JSON 使用工坊原模组的皮肤编号，未封装模组资源，未将临时测试槽写入游戏文件。打开时请保留皮肤与变体。
"""
    output.append(write("阅读说明.txt", notes.encode("utf-8-sig")))
    archive = DEST.with_suffix(".zip")
    tmp = archive.with_suffix(".zip.part")
    with ZipFile(tmp, "w") as z:
        for f in output:
            z.write(
                f,
                f.relative_to(DEST.parent).as_posix(),
                compress_type=ZIP_STORED if f.suffix == ".png" else ZIP_DEFLATED,
            )
    with ZipFile(tmp) as z:
        assert len(z.namelist()) == len(output) and z.testzip() is None
    tmp.replace(archive)
    print(archive, archive.stat().st_size)


if __name__ == "__main__":
    main()
