"""Publish the measured ARK 5.8 White Ray replay. Does not require a running editor."""

import csv
import argparse
import json
from collections import Counter
from pathlib import Path
from shutil import copyfile
from zipfile import ZipFile, ZIP_DEFLATED
from local_data import ROOT, digest, read

BASE = ROOT / "work/output/manta-pie"
ORIG = ROOT / "outputs/方舟工坊实测/工坊原创/逐潮·云海白鳐"
OUT = ORIG.parent / "白鳐-DevKit建造对照"
SHOT = ROOT / "work/desktop/white-ray.json"


def render(session):
    root = BASE / session
    assert root.parent == BASE and session.isalnum()
    OUT.mkdir(parents=True, exist_ok=True)
    files = set()

    def use(source, name):
        dest = OUT / name
        dest.parent.mkdir(exist_ok=True, parents=True)
        copyfile(source, dest)
        if digest(source) != digest(dest):
            raise ValueError(name)
        files.add(name)
        return name

    def save(name, text):
        (OUT / name).write_text(text, encoding="utf8")
        files.add(name)

    source = read(ORIG / "WhiteRay.json")
    assert read(root / "sourceImport.json") == source
    zones = read(BASE.parent / "manta/zones.json")["zones"]
    native = read(root / "sourceCheck.json")["stockFile"]
    theme = read(root / "atelierCheck.json")["atelierReload"]
    assert native["missing"] == theme["missing"] == native["limit"]
    missing = set(native["missing"])
    assert len(missing) == 289
    main = read(root / "run1/job.json")["parts"][0]
    assert main["template"] == read(root / "atelierReload.json")
    assert main["ids"] == [i for i in range(1982) if i not in missing]
    assert read(root / "stockFile.json")["entries"] == [
        source["entries"][i] for i in main["ids"]
    ]
    summary = {}
    stats = {}
    built = {}
    errors = {}
    for key in [
        "run1",
        "west",
        "east",
        "jetty",
        "lower",
        "deck",
        "scale",
        "aligned",
        "base185",
    ]:
        scene = read(root / key / "scene.json")
        (trial,) = scene["stages"]
        assert scene["defaultCollision"] and not scene["diagnostic"]
        assert (
            trial["autoObserved"]
            and trial["nativeRoundtrip"]
            and not trial["changedOnUpload"]
        )
        assert trial["timing"]["restoredClock"] == 1.0
        built[key] = {x: j + 1 for j, x in enumerate(trial["builtOrder"])}
        assert trial["comparison"]["matched"] == len(built[key])
        if scene["state"] == "partial":
            probe = read(root / key / "probe.json")
            errors[key] = {q["index"]: q for q in probe["issues"]}
            assert set(errors[key]) == set(trial["ids"]) - set(built[key])
        else:
            assert (
                scene["state"] == "complete"
                and trial["templateClicks"] == trial["acceptClicks"] == 1
            )
            errors[key] = {}
        stats[key] = dict(
            requested=len(trial["ids"]),
            actual=len(built[key]),
            codes=dict(Counter(r["code"] for r in errors[key].values())),
            timing=trial["timing"],
            fires=trial["fireCount"],
            templateClicks=trial["templateClicks"],
            acceptClicks=trial["acceptClicks"],
            positions=trial["comparison"]["maxPosition"],
            angles=trial["comparison"]["maxDegrees"],
            method=trial["method"],
        )
    assert [len(built[k]) for k in ("run1", "lower", "deck", "aligned", "base185")] == [
        28,
        88,
        185,
        25,
        185,
    ]
    assert set(built["deck"]) == set(built["base185"])
    assert all(len(errors[side]) >= 320 for side in ("east", "west"))
    assert set().union(*(set(built[k]) for k in ("run1", "east", "west", "jetty"))) == {
        i for i, e in enumerate(source["entries"]) if "Floor_" in e["structure"]
    }
    for k in ("aligned", "base185", "run1", "scaled", "visual"):
        folder = root / k if k in ("scaled", "visual") else root / k / "native"
        geo = read(folder / "audit.geometry.json")
        assert geo["snapshotSha256"] == digest(folder / "audit.json")
        summary[k] = geo["groups"]
        if k in ("aligned", "base185", "scaled"):
            t = geo["groups"]["all"]
            assert (
                t["themeOK"]
                == t["vrtOK"]
                == t["fullPoseOK"]
                == t["colorsOK"]
                == t["total"]
            )
            assert t["bse"] == t["bseScaleOK"]
        use(folder / "audit.geometry.csv", f"{k}-geometry.csv")
    report = read(root / "scaled/collision.json")
    pairs = read(root / "scaled/wing-pairs.json")
    control = read(root / "scaled/collision-scale.json")
    assert control["unit"] == control["restored"] == control["original"]
    assert len(control["original"]) == 184 and control["changed"] == 1236
    assert (
        summary["scaled"]["all"]["bseScaleOK"] == 1236
        and summary["visual"]["all"]["bseUnit"] == 1236
    )
    files.add("placement.csv")

    def state(k, i):
        if i in built[k]:
            return "建成"
        if i not in errors[k]:
            return "不在本批"
        return {-3: "无吸附点", 0: "无地面或吸附点", -5: "需要附近地基支撑"}.get(
            errors[k][i]["code"], errors[k][i]["nativeReason"]
        )

    with (OUT / "placement.csv").open("w", encoding="utf-8-sig", newline="") as fp:
        table = csv.writer(fp)
        table.writerow(
            [
                "原稿序号（1起）",
                "分区",
                "建筑类型",
                "X cm",
                "Y cm",
                "Z cm",
                "原稿皮肤参数",
                "原锤结果",
                "原锤建造次序",
                "原锤停工复查原文",
                "移原点复测",
                "移原点结果",
                "移原点复查原文",
                "只降底墙10cm",
                "校正全楼标高",
                "校正后原文",
                "整栋外观对照重检侵占",
                "翼根排除后通过（原稿序号）",
            ]
        )
        for i, (z, e, c) in enumerate(
            zip(zones, source["entries"], report["rows"], strict=True)
        ):
            key = (
                "east"
                if z.startswith("右翼")
                else "west"
                if z.startswith("左翼")
                else "jetty"
                if i in missing
                else None
            )
            assert c["index"] == i
            if key in ("east", "west"):
                assert errors[key][i]["code"] == -3
            table.writerow(
                [
                    i + 1,
                    z,
                    e["structure"].split(".")[-1],
                    *[e["loc"][k] for k in "xyz"],
                    " / ".join(e["skinData"]["stringParams"]),
                    state("run1", i) if i not in missing else "读入时超界",
                    built["run1"].get(i, ""),
                    errors["run1"].get(i, {}).get("nativeReason", ""),
                    key or "",
                    state(key, i) if key else "",
                    errors.get(key, {}).get(i, {}).get("nativeReason", ""),
                    state("lower", i),
                    state("deck", i),
                    errors["deck"].get(i, {}).get("nativeReason", ""),
                    "通过" if c["clear"] else "有阻挡风险",
                    " / ".join(
                        "+".join(map(str, x)) for x in pairs.get(str(i + 1), [])
                    ),
                ]
            )
    sweep = read(root / "run1/sweep.json")
    assert len(sweep) == 20 and all(
        [row[0] for row in values if row[-1]] == [200] for values in sweep.values()
    )
    support = sorted(i + 1 for i, row in errors["deck"].items() if row["code"] == -5)
    assert support == [211, 212, 1438, 1508, 1720, 1722, 1798, 1800]
    assert pairs == {
        "737": [[1377, 1381]],
        "739": [[1377]],
        "1057": [[1447, 1451]],
        "1059": [[1447]],
    }
    assert stats["run1"]["codes"] == {-3: 1480, 0: 185}
    assert (
        report["stats"][""]["disagree"]
        == report["stats"][""]["notClearAtAltitude"]
        == 0
    )
    assert [row["index"] for row in report["rows"] if not row["clear"]] == control[
        "original"
    ]
    assert (
        summary["base185"]["all"]["bseScaleOK"] == 2
        and summary["aligned"]["all"]["bseScaleOK"] == 10
    )
    assert (
        len(
            set(
                i
                for i, e in enumerate(source["entries"])
                if max(abs(e["loc"][dim]) for dim in "xy") > 4500
            )
            ^ missing
        )
        == 0
    )
    details = dict(
        numbering="native.missing / unified.missing / limit 从 0 起，排除邻居、支撑、放置表编号从 1 起",
        testTheme=read(root / "installed.json"),
        snappedHeightCm={
            int(i) + 1: [row[0] for row in values if row[-1]]
            for i, values in sweep.items()
        },
        requiresSupport=support,
        scaleControl={
            k: [idx + 1 for idx in v] if isinstance(v, list) else v
            for k, v in control.items()
        },
        workshopSha256=digest(ORIG / "WhiteRay.template"),
        native=native,
        unified=theme,
        experiment=stats,
        geometry=summary,
        collision=report["stats"],
        excludedNeighbors=pairs,
    )
    save("results.json", json.dumps(details, ensure_ascii=False, indent=2))
    views = []
    photos = []

    def photo(folder, key, target, pose=None):
        (shot,) = folder.glob(key + "[0-9]*.json")
        meta = read(shot)
        path = shot.with_suffix(".png")
        if pose:
            for field in ["name", "fov", "eye", "aim"]:
                assert meta[field] == pose[field], (field, path)
        photos.append(dict(file=target, sha256=digest(path), **meta))
        return use(path, target)

    def grab(key):
        return photo(
            root
            / "scaled"
            / (
                "overhead"
                if key == "top" and (root / "scaled/overhead").is_dir()
                else "photos"
            ),
            key,
            "visual/" + key + ".png",
            poses[key],
        )

    poses = {v["name"]: v for v in read(SHOT)}
    rawposes = {v["name"]: v for v in read(ORIG / "review.json")["shots"]}
    for k in "hero front top fly tail wing court garden arrival inside span underwing room balcony view".split():
        v = poses[k]
        assert all(v[field] == rawposes[k][field] for field in ["eye", "aim", "fov"])
        assert rawposes[k]["sha256"] == digest(ORIG / (k + ".png"))
        w = use(ORIG / (k + ".png"), "workshop/" + k + ".png")
        n = (
            photo(root / "run1/native/photos", k, "native/" + k + ".png", v)
            if k in ("hero", "front", "tail", "wing", "court", "arrival", "inside")
            else None
        )
        views.append(
            dict(name=k, caption=v["caption"], workshop=w, native=n, visual=grab(k))
        )
    for key, stems in [
        ("run1", "foundation"),
        ("base185", "base deck side"),
        ("aligned", "scale above side"),
    ]:
        for k in stems.split():
            photo(root / key / "native/photos", k, key + "-" + k + ".png")
    for k in ["left", "right"]:
        photo(root / "scaled/detail", k, k + ".png")
    photo(root / "visual/photos", "hero", "unscaled.png", poses["hero"])
    save("cameras.json", json.dumps(photos, ensure_ascii=False, indent=2))

    tests = [
        (
            "01",
            "原稿在地基处停下",
            "原版锤读入 1,693 件。另有 289 件至少一个水平坐标的绝对值超过 4,500 cm，其中左右翼各 84 件，尾段 121 件。移到另一处再次触发后，共建成 28 块地基。其余 1,480 件返回无吸附点，185 件返回无地面或吸附点。",
            [
                (
                    "run1-foundation",
                    "原稿实拍 · 为便于观察，拍摄时隐藏了玩家和未建成的投影。",
                )
            ],
        ),
        (
            "02",
            "把底墙降 10 cm，沿主甲板继续试建",
            "地基上方第一排的 20 个连接位置均在 200 cm 处吸附，原稿用了 210 cm。仅校正三排墙与门框，建成数从 28 增至 88。把上部整体下移 10 cm 后建成 185 件。取这批构件单独生成验证模板，原版锤建完 185 件，在完工菜单选一次模板皮肤并确认。下图均为这次独立完工实拍。",
            [
                (
                    "base185-base",
                    "独立完工 · 185 / 185 件，全部核对了主题、变体、位置、朝向和染色。",
                ),
                ("base185-deck", "主甲板 · 两只装饰箱的可见模型均按 1.09 倍缩放。"),
                (
                    "base185-side",
                    "侧向观察 · 整栋校正试验中，另有 8 件明确要求附近地基支撑，原稿编号为 211、212、1438、1508、1720、1722、1798、1800。",
                ),
            ],
        ),
        (
            "03",
            "把翼板和装饰箱单独交给原版锤",
            "抽出 25 件另排成试验台，保留皮肤和 BSE。第一轮有 5 块天花板未吸附，只把这 5 块的朝向从 0° 转到 180° 再试，25 件全部建成。完工选择一次模板皮肤并确认，10 处缩放全部符合目标。",
            [
                (
                    "aligned-scale",
                    "缩放实拍 · 两块翼板均为 2 倍，其余三块天花板分别为 1.83、1.74、1.47 倍。",
                ),
                (
                    "aligned-above",
                    "俯视 · 5 只装饰箱分别为 0.32、0.86、0.88、0.65、1.54 倍。",
                ),
                (
                    "aligned-side",
                    "侧视 · 本次改变了试件位置，不能由此推断原稿双翼获得了支撑。",
                ),
            ],
        ),
        (
            "04",
            "在独立场景检查翼根",
            "原稿左右翼各 320 件，分别平移模板原点后均能读入。640 件在两次独立施工中均返回无吸附点。下图为整栋按坐标直接摆放后的近照。对已摆好的每个构件排除自身重查侵占，共 184 件有阻挡风险，双翼占 4 件。以下编号均从 1 开始。",
            [
                (
                    "left",
                    "左翼 · 第 737 件同时排除 1377 和 1381 后通过，第 739 件排除 1377 后通过。",
                ),
                (
                    "right",
                    "右翼 · 第 1057 件同时排除 1447 和 1451 后通过，第 1059 件排除 1447 后通过。",
                ),
            ],
        ),
        (
            "05",
            "同一座白鳐，两次读取缩放",
            "以下为直接放置的外观对照。仅应用变体时，1,236 个 BSE 值已写入，但模型仍为 1 倍。另行调用皮肤蓝图的 ScaleSkin 后，逐件测量可见模型，1,236 处均符合目标。再把缩放全部重置为 1 倍并恢复，阻挡的 184 个编号完全相同。",
            [
                ("unscaled", "仅更新皮肤变体 · 可见模型保留默认尺寸。"),
                (
                    "visual/hero",
                    "应用皮肤缩放 · 整栋外观对照。1,088 件普通结构和 148 只装饰箱使用了 BSE。",
                ),
            ],
        ),
    ]
    blocks = []
    for num, title, note, slides in tests:
        figs = "".join(
            f'<figure><a href="{img}.png"><img loading="lazy" alt="{label}" src="{img}.png"></a><figcaption>{label}</figcaption></figure>'
            for img, label in slides
        )
        blocks.append(
            f"<section><small>WHITE RAY　 /　{num}</small><h2>{title}</h2><p>{note}</p><div>{figs}</div></section>"
        )
    save(
        "tests.html",
        """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>逐潮 · 云海白鳐　施工实录</title>
<style>
*{box-sizing:border-box}body{max-width:1440px;margin:auto;padding:4vw;background:#091d2b;color:#f6f3ea;font:16px/1.8 "Microsoft YaHei UI",sans-serif}
h1,h2{font-family:STZhongsong,SimSun,serif;line-height:1.35}h1{font-size:clamp(26px,4vw,46px)}h2{margin:12px 0 0}
p{color:#acccd5;max-width:61em}a,small{color:#82e1dc;text-decoration:none}a:hover,figcaption{color:#eac481}small{letter-spacing:.2em}
section{border-top:1px solid #acccd532;padding:36px 0}div{display:grid;grid-template-columns:1fr 1fr;gap:26px}
figure{margin:0}figure:first-child:nth-last-child(odd){grid-column:1/-1}figcaption{font-size:14px}img{width:100%}
@media(max-width:850px){div{grid-template-columns:1fr}}
</style><body><a href="index.html">← 返回同机位对照</a>　　 <a href="placement.csv">查看逐件记录 ↗</a>
<h1>逐潮 · 云海白鳐　施工实录</h1>
<p>DevKit 5.8.3　/　单机 PIE　/　默认放置碰撞　/　原版模板锤　/　临时统一主题 7301</p>
<p>第 01 至 03 组为原版锤施工实拍。第 04 至 05 组采用独立场景直接摆放。点照片可看原图。</p>"""
        + "".join(blocks)
        + """<a href="index.html#visual">查看 15 组整栋同机位对照 →</a></body></html>""",
    )
    data = dict(
        title="逐潮 · 云海白鳐",
        metrics=[
            dict(label=a, value=b, note=c)
            for a, b, c in [
                ("原稿实际建成", "28 / 1,693", "另有 289 件在读取时超界"),
                ("双翼分区复测", "0 / 640", "左右翼各 320 件缺少吸附点"),
                ("原版锤独立完工", "185 + 25", "两次独立试验，各选一次模板皮肤"),
                ("原版锤缩放实测", "12 / 12", "含两块 2 倍翼板"),
                ("独立场景外观缩放", "1,236 / 1,236", "直接摆放并调用皮肤缩放函数"),
            ]
        ],
        summary=[
            "本机 DevKit 5.8.3 单机测试，使用原版模板锤和默认放置碰撞。统一主题 7301 临时启用了皮肤缩放，范围 0.1 至 5 倍。原稿未改动。未在正式游戏或服务器验证。",
            "第一排连接点比原稿低 10 cm。上部整体下移 10 cm 后建成 185 件，另有 8 件明确缺少附近地基支撑。双翼还需要补出连续可吸附的结构。",
            "直接摆放整栋后复查，184 件存在阻挡风险，其中双翼占 4 件。关闭并恢复全部缩放后，风险编号完全一致。该数值不能当作原版锤会拒建的件数。",
            "两边使用相同的相对机位、目标点与水平视场角，画幅略有不同。点击图片放大，滚轮缩放，拖动平移，方向键切换镜头。",
        ],
        views=views,
        links=[
            dict(name=a, url=b)
            for a, b in [
                ("施工实录与翼根近照", "tests.html"),
                ("1,982 件放置明细", "placement.csv"),
                ("185 件完工核验", "base185-geometry.csv"),
                ("25 件缩放试验", "aligned-geometry.csv"),
                ("整栋外观核验", "scaled-geometry.csv"),
                ("实验数据", "results.json"),
                ("机位记录", "cameras.json"),
            ]
        ],
    )
    page = (
        Path(__file__).with_name("manta_compare.html").read_text(encoding="utf-8-sig")
    )
    save(
        "index.html", page.replace("__RAY_DATA__", json.dumps(data, ensure_ascii=False))
    )
    archive = OUT.with_suffix(".zip")
    with ZipFile(archive, "w", compression=ZIP_DEFLATED, compresslevel=1) as z:
        for name in sorted(files):
            z.write(OUT / name, name)
    with ZipFile(archive) as z:
        assert set(z.namelist()) == files and z.testzip() is None
    print(archive, len(files), archive.stat().st_size)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--session", default="ray1")
    render(cli.parse_args().session)
