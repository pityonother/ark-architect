"""Stage a verified local workshop card or collect the checked release in outputs."""

import argparse
import csv
import json
from pathlib import Path
from shutil import copyfile
from zipfile import ZipFile, ZIP_DEFLATED

from local_data import ROOT, STORE, checked, digest, read
from manta_review import BASE, DEFAULTS

CARD = STORE / "collections/originals"
OUT = ROOT / "outputs/方舟工坊实测/工坊原创/逐潮·云海白鳐"


def copy(source, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    copyfile(source, dest)
    if digest(source) != digest(dest):
        raise IOError(dest)


def verify(album):
    model = read(BASE / "manta.json")
    project = read(BASE / "WhiteRay.arkwork")
    report = read(album / "review.json")
    n = len(model["entries"])
    scene = report["scene"]
    if (
        json.loads(project["templateText"]) != model
        or digest(BASE / "manta.json") != report["inputSha256"]
        or report["coverSha256"] != digest(album / "WhiteRay.jpg")
        or scene["rendered"] != n
        or scene["partial"]
        or scene["missingSkins"]
        or scene["missingModels"]
    ):
        raise ValueError("工程与取景记录不符，请重新生成并拍摄")
    for shot, pose in zip(report["shots"], DEFAULTS, strict=True):
        if (
            any(shot[k] != pose[k] for k in ("name", "eye", "aim", "fov", "caption"))
            or digest(checked(album, shot["file"])) != shot["sha256"]
            or any(shot["check"]["failures"])
        ):
            raise ValueError("请核对机位 " + pose["name"])
    return model, report


def parts(model, out):
    zones = read(BASE / "zones.json")["zones"]
    with out.open("w", encoding="utf-8-sig", newline="") as table:
        rows = csv.writer(table)
        rows.writerow(
            [
                "序号",
                "区域",
                "建筑类",
                "X (厘米)",
                "Y (厘米)",
                "Z (厘米)",
                "Pitch",
                "Yaw",
                "Roll",
                "模组编号",
                "主题",
                "皮肤参数",
                *(f"染区{i + 1}" for i in range(6)),
            ]
        )
        for i, (e, zone) in enumerate(zip(model["entries"], zones, strict=True), 1):
            rows.writerow(
                [
                    i,
                    zone,
                    e["structure"].split(".")[-1],
                    *(e["loc"][k] for k in ["x", "y", "z"]),
                    *(e["rot"][k] for k in ["pitch", "yaw", "roll"]),
                    e["skinId"],
                    e["skinVariant"],
                    " / ".join(e["skinData"]["stringParams"]),
                    *e["colors"],
                ]
            )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--album", type=Path, default=BASE / "album")
    cli.add_argument(
        "--stage",
        action="store_true",
        help="Only prepare the cover and arkwork for desktop_build.py",
    )
    args = cli.parse_args()
    album = args.album
    model, report = verify(album)
    card_files = (BASE / "WhiteRay.arkwork", album / "WhiteRay.jpg")
    if args.stage:
        for source in card_files:
            copy(source, CARD / source.name)
        print("Ready for library build", CARD)
        return
    smoke = BASE / "smoke"
    result = read(smoke / "verification.json")
    if (
        any(digest(CARD / f.name) != digest(f) for f in card_files)
        or result["inputSha256"] != report["inputSha256"]
        or result["export"]["templateSha256"] != digest(BASE / "WhiteRay.template")
        or not result["export"]["reimportMatchesSource"]
        or not result["edit"]["undoMatchesSource"]
        or sorted(result["visited"])
        != sorted(s["stop"] for s in DEFAULTS if s.get("stop"))
    ):
        raise ValueError("请重新打包并通过 manta_smoke.py 检查")
    # Only generated pieces, UE class references and local screenshots. No Mod assets.
    files = {f.name: f for f in card_files}
    files.update(
        {
            "WhiteRay.json": BASE / "manta.json",
            "WhiteRay.template": BASE / "WhiteRay.template",
            "verification.json": smoke / "verification.json",
            "01-card.png": smoke / "01-card.png",
            "02-open.png": smoke / "02-open.png",
            "index.html": album / "index.html",
            "review.json": album / "review.json",
        }
    )
    for s in report["shots"]:
        files[s["file"]] = album / s["file"]
    for name, source in files.items():
        copy(source, checked(OUT, name))
    parts(model, OUT / "构件分区.csv")
    scene = report["scene"]
    guide = f"""# {model["name"]}

{model["description"]}

在方舟建筑工坊 V2 的「作品与实测」中选择「精选作品」，点第一张卡。也可直接导入 WhiteRay.arkwork。修改后另存为自己的工程，可以保留本次原稿。

从「俯瞰」看双翼和尾桥，再切到「花廊」「潮汐厅」「月庭」。另有「全景」「回望」「花园」「茶室」「卧房」机位。打开 index.html 可看 {len(report["shots"])} 张工坊实拍。

工程共 {scene["count"]} 件，含 {scene["boxes"]} 个装饰箱。构件分区.csv 按原工程的次序从 1 编号，记录所属区域、位置、旋转、皮肤、变体、缩放和染区。新插入或删除构件后序号会变化。

WhiteRay.template 和 WhiteRay.json 是同一套模板锤数据。在工坊重新导入这两种文件时，请勾选保留皮肤。模型和贴图来自本机资源库，工程仅引用这些资源。

此版本使用自由旋转、叠放以及 {scene["bse"]} 处 BSE 参数。已核对模板锤导出、回读和工坊显示。游戏中的支撑、碰撞、皮肤应用和自动建造仍需验证。
"""
    (OUT / "读我.md").write_text(guide, encoding="utf-8")
    archive = OUT.with_suffix(".zip")
    with ZipFile(archive, "w", compression=ZIP_DEFLATED) as z:
        for name in [*files, "构件分区.csv", "读我.md"]:
            z.write(OUT / name, name)
    with ZipFile(archive) as z:
        if z.testzip() is not None:
            raise ValueError("压缩包校验失败")
    print(
        "Verified",
        len(model["entries"]),
        "parts",
        len(report["shots"]),
        "shots",
        archive,
    )


if __name__ == "__main__":
    main()
