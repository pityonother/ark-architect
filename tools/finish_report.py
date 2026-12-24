"""Build an offline, local-only report from verified 5.8 PIE captures.

No installed assets, game modules or player data are packaged. The native
templates are exact copies of the two reproducible test runs. The photos
are unaltered captures of two distinct, explicitly named PIE trials.
"""

from pathlib import Path
import argparse
import base64
import csv
import hashlib
import json
import math
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from work.devkit import (  # noqa: E402
    finish_plan,
    finish_proof as fp,
    rose_research as study,
    visual_compare,
)

SRC = ROOT / "work/devkit/rose-map"
read = study.read
PRIMARY = "rose-tier03"
SAMPLE = "rose-mini02"
RETURNS = ("native-return-01.template", "native-return-02.template")
CATEGORIES = {
    "Floor_Stone_C": "石地基",
    "Wall_Stone_C": "石墙",
    "Pillar_Stone_C": "石柱",
    "Pillar_Half_Stone_C": "石半柱",
    "Pillar_Flat_Stone_C": "石扁柱",
    "Railing_Wood_C": "木栏杆",
    "BP_DoubleDoor_Stone_C": "石双开门",
    "BP_DoubleDoorframe_Stone_C": "石双开门框",
    "Ceiling_Stone_C": "石天花板",
    "BP_Ramp_Stone_C": "石斜坡",
    "WoodTable_C": "木桌",
    "StorageBox_Huge_C": "大型储物柜",
    "StructureBP_WoodChair_C": "木椅",
    "StructureBP_WoodBench_C": "木长椅",
    "StructureBP_DecorBox_Small_C": "小装饰箱",
    "StorageBox_Large_C": "储物柜",
    "Greenhouse_Ceiling_C": "温室天花板",
    "StorageBox_AnvilBench_C": "铁匠台",
    "StorageBox_Fabricator_C": "机床",
    "MetalRoof_SM_C": "金属斜屋顶",
    "SimpleBed_C": "简易床",
    "StructureBP_Roof_Corner_Right_Metal_C": "金属右转角屋顶",
    "StructureBP_Roof_Corner_Left_Metal_C": "金属左转角屋顶",
    "Greenhouse_Sloped_Wall_Right_C": "温室右斜墙",
    "Greenhouse_Sloped_Wall_Left_C": "温室左斜墙",
    "Greenhouse_Roof_C": "温室斜屋顶",
    "Greenhouse_Wall_C": "温室墙",
}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def compact(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def put(path, data):
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=1, allow_nan=False), "utf8"
    )


def stage_file(src, dest):
    if dest.exists():
        if sha(src) != sha(dest):
            raise FileExistsError(dest)
    else:
        shutil.copyfile(src, dest)


def verify_photos(root, folder, output):
    legacy = root / "mounted/rose-compact02"
    a, b = read(legacy / "scene.json"), read(folder / "scene.json")
    records = read(legacy / "photos/native-poses.json")
    expected = read(root / "poses.json")["poses"]
    if len(a["stages"]) != 5 or len(b["stages"]) != 2 or len(expected) != 9:
        raise ValueError("对照场景版本不符")
    for n, pose in enumerate(expected, 1):
        older = records[str(n)]
        now = read(folder / f"photos/observed-{n:02}.json")
        if (
            math.dist(older["rot"], now["rot"]) > 0.01
            or older["observed"]["delta"] > 0.1
            or now["delta"] > 0.1
        ):
            raise ValueError("相机记录不符")
        for j, p, label, src in [
            (a, older, "five", legacy / f"photos/native-{n:02}00000.png"),
            (b, now, "pair", folder / f"photos/current-{n:02}.png"),
        ]:
            eye = [
                x - y for x, y in zip(p["eye"], j["stages"][0]["origin"], strict=True)
            ]
            with src.open("rb") as f:
                size = struct.unpack(">II", f.read(24)[16:])
            if (
                size != (2228, 1213)
                or math.dist(eye, pose["eye"]) > 0.1
                or abs(p["fov"] - pose["horizontalFov"]) > 0.02
            ):
                raise ValueError("截图尺寸或取景不符")
            stage_file(src, output / f"{label}-{n:02}.png")
    return expected


def check_again(root, source, workshop, shapes):
    runs = root / "picker"
    scene = read(runs / PRIMARY / "scene.json")
    rows = study.original(source)
    if {r["i"]: r["entry"] for r in workshop} != rows:
        raise ValueError("预览工程已变化")
    stats = []
    for d in (runs / PRIMARY, runs / "rose-tier02", root / "gable/verify-duo"):
        run = d.name
        s = read(d / "scene.json")
        if (
            read(d / "job.json") != finish_plan.tiers(source, run)
            or s["state"] != "complete"
            or not s["defaultCollision"]
            or s["diagnostic"]
        ):
            raise ValueError("复跑工程变化")
        for i, (stage, control) in enumerate(
            zip(s["stages"], scene["stages"], strict=True), 1
        ):
            name = f"{i:02}.template"
            if (
                sha(d / name) != sha(runs / PRIMARY / name)
                or stage["builtOrder"] != control["builtOrder"]
                or not stage["nativeRoundtrip"]
                or stage["changedOnUpload"]
                or not stage["autoObserved"]
                or stage["comparison"]["missing"]
                or stage["comparison"]["unexpected"]
                or stage["issues"]
                or not stage["accepted"]
                or not stage["selected"]
            ):
                raise ValueError("实测文件或实测建造顺序有变化")
        actors = read(d / "snapshot-native.json")
        origin = s["stages"][0]["origin"]
        names = {i: a for z in s["stages"] for i, a, *_ in z["comparison"]["pairs"]}
        for a in actors:
            e = rows[a["id"]]
            point = [e["loc"][k] + v for k, v in zip("xyz", origin)]
            if (
                names[a["id"]] != a["name"]
                or math.dist(point, a["location"]) > 0.1
                or study.verdict.rotation_error(study.verdict.rpy(e), a["rotation"])
                > 0.1
            ):
                raise ValueError("快照没有对到同一实体")
        vis = visual_compare.compare_snapshot(workshop, actors, shapes, origin)
        summary = study.mark(rows, actors, vis)
        if (
            summary["alteredBare"]
            or summary["dyeDifferences"]
            or summary["all"]["exact"] != 384
        ):
            raise ValueError("实测外观结果有变化，请重新解释")
        stats.append((summary, {x["id"]: x for x in vis}))
    if any(s[0] != stats[0][0] for s in stats):
        raise ValueError("复测外观核对不一致")
    prior = read(root / "rose-compact02-native-report.json")
    if prior["summary"]["all"]["exact"] != 1947:
        raise ValueError("缺少五锤对照")
    return stats[0]


def cpp_reports(dest, db, exe):
    stage_file(exe, dest / "HammerLab.exe")
    code = ROOT / "work/hammer_lab"
    for f in (
        "CMakeLists.txt",
        "skin_flow.hpp",
        "tests.cpp",
        "main.cpp",
        "finish_search.hpp",
    ):
        stage_file(code / f, dest / f)
    guide = (code / "README.md").read_text("utf8")
    (dest / "README.md").write_text(
        guide.replace("../../docs/hammer-finish.md", "../算法与实测/hammer-finish.md"),
        "utf8",
    )
    results = []
    for key in (
        "palace",
        "mini",
        "cancel",
        "prefix-06",
        "prefix-11",
        "prefix-rose",
        "gap-0369",
    ):
        path = dest / f"{key}.tsv"
        cmd = [exe, db, "--finish", key, "--tsv", path]
        output = subprocess.run(cmd, text=True, capture_output=True, check=True).stdout
        if "disagreements=0" not in output:
            raise ValueError("C++ 回放和现场不一致")
        results.append(output)
    (dest / "核对结果.txt").write_text("\n".join(results), encoding="utf8")
    (dest / "双击回放.cmd").write_text(
        '@echo off\nsetlocal\ncd /d "%~dp0"\nfor %%C in (palace mini cancel prefix-06 prefix-11 prefix-rose gap-0369) do (\n  HammerLab.exe finish.sqlite --finish %%C\n  if errorlevel 1 goto :bad\n)\npause\nexit /b 0\n:bad\necho Replay failed.\npause\nexit /b 1\n',
        "ascii",
    )
    stage_file(db, dest / "finish.sqlite")


def details(db, root, study_rows, proof, target):
    out = []
    query = "select * from evidence where run=? order by stage,built"
    sql = sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)
    sql.row_factory = sqlite3.Row
    current = root / "picker" / PRIMARY
    snap = {a["id"]: a for a in read(current / "snapshot-native.json")}
    allowed = {}
    for n in (1, 2):
        for i, r in read(current / f"valid-{n:02}.json").items():
            allowed[int(i)] = sorted(int(k) for k, v in r["eligible"].items() if v)
    with (target.parent / "C++回放/palace.tsv").open(encoding="utf8") as f:
        predictions = {int(x["id"]): x for x in csv.DictReader(f, delimiter="\t")}
    with (target / "构件实录.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "锤",
                "锤内实建次序(1起)",
                "原稿ID(0起)",
                "文件下标(0起)",
                "上传下标(0起)",
                "按锤次数累计",
                "建筑",
                "原稿类",
                "模板标记类",
                "原稿X厘米",
                "原稿Y厘米",
                "原稿Z厘米",
                "原稿俯仰",
                "原稿偏航",
                "原稿翻滚",
                "实体",
                "实测X厘米",
                "实测Y厘米",
                "实测Z厘米",
                "原稿系列",
                "文件系列",
                "原稿VRT",
                "文件VRT",
                "实测系列",
                "实测VRT",
                "预期模型",
                "实测模型",
                "蓝图适用系列",
                "条件推演系列",
                "条件推演VRT",
            ]
        )
        for r in sql.execute(query, ("palace",)):
            i = r["id"]
            a = snap[i]
            cl = r["structure"].split(".")[-1]
            e = study_rows[i]
            x = predictions[i]
            skin = r["target_series"]
            target_data = json.loads(r["target_data"])
            appearance = proof.get(i, {})
            hit = bool(skin and appearance["exact"])
            if (
                r["wire_data"] != r["target_data"]
                or x["correct"] != "1"
                or x["predicted_data"] != r["target_data"]
                or r["after_series"] != a["cosmetic"]
                or r["actor"] != a["name"]
                or hit
                != bool(
                    skin
                    and r["after_series"] == skin
                    and r["after_data"] == r["target_data"]
                )
            ):
                raise ValueError(f"参数、模型或回放不一致 #{i}")
            xyz = [e["loc"][k] for k in "xyz"]
            rotation = [e["rot"][k] for k in ("pitch", "yaw", "roll")]
            actual = " / ".join(c["asset"].split(".")[-1] for c in a["visible"])
            goal = (
                " / ".join(q.split("/")[-1] for q in appearance.get("wanted", []))
                or actual
            )
            vrt = " ".join(target_data["stringParams"])
            got = " ".join(a["strings"])
            label = CATEGORIES[cl]
            row = dict(
                id=i,
                stage=r["stage"],
                built=r["built"],
                file=r["file_idx"],
                upload=r["upload_idx"],
                name=label,
                origin=xyz,
                rot=rotation,
                wire=r["wire_series"],
                target=skin,
                allow=allowed[i],
                vrt=vrt,
                seen=r["after_series"],
                actual=got,
                model=actual,
                want=goal,
                actor=a["name"],
            )
            out.append(row)
            writer.writerow(
                [
                    r["stage"],
                    r["built"] + 1,
                    i,
                    r["file_idx"],
                    r["upload_idx"],
                    r["press"],
                    label,
                    cl,
                    r["wire_structure"].split(".")[-1],
                    *xyz,
                    *rotation,
                    a["name"],
                    *a["location"],
                    skin,
                    r["wire_series"],
                    vrt,
                    vrt,
                    r["after_series"],
                    got,
                    goal,
                    actual,
                    " / ".join(map(str, allowed[i])),
                    x["predicted"],
                    vrt,
                ]
            )
    sql.close()
    return out


def verify_roof_controls(base):
    """All three tower variants have the same 54-actor prefix and camera."""

    def stage(folder):
        scene = read(folder / "scene.json")
        row = scene["stages"][0]
        c = row["comparison"]
        if (
            not scene["defaultCollision"]
            or scene["diagnostic"]
            or row["invalidSkins"]
            or not row["nativeRoundtrip"]
            or not row["autoObserved"]
            or row["changedOnUpload"]
            or c["unexpected"]
            or c["flipDifferences"]
            or c["maxPosition"] > 0.1
            or c["maxDegrees"] > 0.1
            or c["matched"] != len(row["builtOrder"])
        ):
            raise ValueError("角塔对照组改变了放置条件")
        return row

    head = stage(base / "full01")
    missing = finish_plan.RESERVED
    test = read(base / "full01/gables.json")
    if (
        head["count"] != 1902
        or len(head["builtOrder"]) != 1518
        or len(test) != 24
        or len({tuple(m["view"]) for m in test}) != 24
        or len({tuple(m["player"]) for m in test}) != 1
        or any(
            m["allowed"]
            or len(m["details"]) != 4
            or {x["index"] for x in m["details"]} != missing
            or any(x["code"] != 0 or x["snap"] or x["parent"] for x in m["details"])
            for m in test
        )
    ):
        raise ValueError("同站位换角度未重现实测阻塞")
    cases = []
    required = {1517: (1068, 14), 1519: (1064, 15)}
    for key, added in [
        ("tower05", [1068, 1065]),
        ("tower02", [1069, 1064]),
        ("tower03", [1068, 1064]),
    ]:
        row = stage(base / key)
        trace = row["roofChecks"]
        before, after = trace[1:3]
        allowed = {i for i, (parent, _) in required.items() if parent in added}
        if (
            row["count"] != 58
            or before["at"] != 54
            or after["at"] != 56
            or any(v["ok"] or v["snap"] for v in before["flags"].values())
            or set(after["order"][-2:]) != set(added)
            or set(row["builtOrder"][56:]) != allowed
            or len(row["builtOrder"]) != 56 + len(allowed)
            or before["order"] != after["order"][:54]
            or before["view"] != after["view"]
            or before["player"] != after["player"]
        ):
            raise ValueError("塔顶试验输入或结果不一致")
        if cases and any(
            before[k] != cases[0]["before"][k] for k in ("view", "player", "order")
        ):
            raise ValueError("分组基线未对齐")
        for i, (parent, slot) in required.items():
            result = after["flags"][str(i)]
            if (
                result["ok"] != (i in allowed)
                or result["snap"] != result["ok"]
                or result["parent"] != (parent if i in allowed else None)
                or result["ok"]
                and (result["slot"] != slot or result["mine"] != 7)
            ):
                raise ValueError("吸附父件不符")
        cases.append(dict(run=key, before=before, after=after, built=row["builtOrder"]))
    return dict(
        early=1518, expected=1522, total=1902, samePositionChecks=test, towers=cases
    )


def make_evidence(root, source, workshop, shapes, output, exe):
    matrix = read(root / "source-study/supported-27.json")
    pick = root / "picker"
    primary = pick / PRIMARY
    mini = pick / SAMPLE
    folders = [
        output / q for q in ("实测记录", "模板锤", "原生JSON", "对照照片", "C++回放")
    ]
    for path in folders:
        path.mkdir(exist_ok=True, parents=True)
    archive, raw, inputs, photos, cpp = folders
    notes = output / "算法与实测"
    notes.mkdir(exist_ok=True)
    stage_file(ROOT / "docs/hammer-skin-source.md", notes / "hammer-skin-source.md")
    doc = (ROOT / "docs/hammer-finish.md").read_text("utf8")
    for src, local in (
        ("../work/devkit/rose-map/mini-guide.txt", "../先做18件小样.txt"),
        ("../work/devkit/rose-map/duo-guide.txt", "../施工说明.txt"),
        ("../work/hammer_lab/README.md", "../C++回放/README.md"),
    ):
        doc = doc.replace(src, local)
    (notes / "hammer-finish.md").write_text(doc, "utf8")
    support = verify_roof_controls(root / "gable")
    repeated = root / "gable/verify-duo"
    support["wholePalace"] = read(repeated / "cap-support.json")
    full = support["wholePalace"]
    expected = {1517: (1068, 14), 1519: (1064, 15), 1632: (1438, 15), 1634: (1442, 14)}
    if full["at"] != 201 or {int(k) for k in full["hits"]} != set(expected):
        raise ValueError("整宫檐部检查时机或数量不符")
    for ident, (parent, point) in expected.items():
        hit = full["hits"][str(ident)]
        if (
            hit["code"] <= 0
            or not hit["snapped"]
            or not hit["eligible"]
            or (hit["parent"], hit["parentPoint"], hit["childPoint"])
            != (parent, point, 7)
        ):
            raise ValueError("未从转角屋顶取得实际吸附点")
    measures = fp.verify_palace(source, repeated, matrix)
    put(archive / "檐部支撑对照.json", support)
    put(archive / "交叉复测.json", measures)
    for src, name in (
        ("mini-guide.txt", "先做18件小样.txt"),
        ("duo-guide.txt", "施工说明.txt"),
    ):
        body = (SRC / src).read_text("utf8")
        (output / name).write_text(body, encoding="utf-8-sig")
    with tempfile.TemporaryDirectory(prefix="AA-verify-") as base:
        db = Path(base) / "finish.sqlite"
        details_base = fp.build(db, source, pick, matrix)
        cpp_reports(cpp, db, exe)
    poses = verify_photos(root, primary, photos)
    put(archive / "相机方位.json", poses)
    goals = study.original(source)
    metrics, vis = check_again(root, source, workshop, shapes)
    observed = details(cpp / "finish.sqlite", root, goals, vis, archive)
    for d, i, name in [
        (mini, 1, "00-MenuTest18"),
        (primary, 1, "01-Palace"),
        (primary, 2, "02-Roof"),
    ]:
        stage_file(d / f"{i:02}.template", raw / f"{name}.template")
        put(inputs / f"{name}.json", read(d / "job.json")["parts"][i - 1]["template"])
    for case in ("rose-mini01", "rose-save18"):
        if sha(pick / case / "01.template") != sha(mini / "01.template"):
            raise ValueError("试件文件改变")
    stage_file(
        pick / "rose-save18/sample-return.template",
        archive / "18件_仅选模板皮肤_实测回存.template",
    )
    stage_file(pick / "rose-save18/selection.json", archive / "18件_补选记录.json")
    for src, name in [
        ("cancel-03/picker-01.json", "完工菜单生命周期.json"),
        ("prefix-rose/timeline-01.json", "第12件切换到花园.json"),
        ("four-choices/timeline-01.json", "四个候选对照.json"),
    ]:
        stage_file(pick / src, archive / name)
    for i, r in enumerate(read(primary / "scene.json")["stages"], 1):
        for kind in ("valid", "stock"):
            stage_file(primary / f"{kind}-{i:02}.json", archive / f"{kind}-{i:02}.json")
        put(
            archive / f"第{i}锤记录.json",
            {
                k: r.get(k)
                for k in [
                    "snapped",
                    "snapParent",
                    "origin",
                    "parentLocation",
                    "firstStand",
                    "timing",
                    "order",
                    "builtOrder",
                    "viewChecks",
                    "pressesAt",
                    "skinChecks",
                    "available",
                    "selected",
                    "accepted",
                    "customItemCount",
                    "missingSkinRights",
                ]
            },
        )
    put(archive / "实测汇总.json", dict(verification=details_base, actual=metrics))
    results = dict(
        rows=observed,
        design=[goals[i] for i in range(len(goals))],
        mini=read(mini / "job.json")["targets"][0],
        views=[p["label"] for p in poses],
    )
    put(archive / "核对页数据.json", results)
    auto = read(repeated / "native-auto.json")
    boxes = read(repeated / "native-boxes.json")
    omitted = {
        i
        for i, e in goals.items()
        if e["structure"].endswith(".StructureBP_DecorBox_Small_C")
    }
    overlap = set(boxes["included"]) & set(auto["included"])
    if (
        len(omitted) != 293
        or set(auto["missing"]) != omitted
        or set(auto["included"]) != set(goals) - omitted
        or overlap != {0, 378, 603}
        or set(boxes["included"]) != omitted | overlap
        or not all(accepted for _, accepted in boxes["added"])
    ):
        raise ValueError("原版锤回存范围或装饰箱补选发生变化")
    for name in RETURNS:
        stage_file(repeated / name, archive / name)
    tool = subprocess.run(
        ["node", SRC / "duo-verify.mjs", output, repeated],
        capture_output=True,
        encoding="utf8",
    )
    if tool.returncode:
        raise ValueError("原生文件交叉验证失败 " + tool.stderr[:500])
    put(
        archive / "整宫回存交叉核对.json",
        dict(
            result=json.loads(tool.stdout),
            samples=read(repeated / "select-sweep.json"),
            initial=auto,
            second=boxes,
        ),
    )
    return results


def render(output):
    data = read(output / "实测记录/核对页数据.json")
    data["returns"] = [
        dict(
            name=f,
            content=base64.b64encode((output / "实测记录" / f).read_bytes()).decode(),
        )
        for f in RETURNS
    ]
    data["saved"] = base64.b64encode(
        (output / "实测记录/18件_仅选模板皮肤_实测回存.template").read_bytes()
    ).decode()
    compressed = base64.b64encode(zlib.compress(compact(data).encode(), 9)).decode()
    esbuild = ROOT / "work/node_modules/@esbuild/win32-x64/esbuild.exe"
    if not esbuild.is_file():
        esbuild = Path(shutil.which("esbuild") or "esbuild")
    js = subprocess.run(
        [
            esbuild,
            SRC / "duo.js",
            "--bundle",
            "--target=es2021",
            "--format=iife",
            "--minify",
            "--charset=utf8",
        ],
        stdout=subprocess.PIPE,
        check=True,
    ).stdout.decode("utf8")
    css = (SRC / "duo.css").read_text("utf8")
    html = (SRC / "duo.html").read_text("utf8")
    if "</script" in js.lower() or "</style" in css.lower():
        raise ValueError("unsafe inline content")
    html = (
        html.replace("@@STYLE@@", css)
        .replace("@@DATA@@", compressed)
        .replace("@@SCRIPT@@", js)
    )
    (output / "绯蔷宫完工核对.html").write_text(html, "utf8")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("--study", type=Path, help="verified PIE study directory")
    cli.add_argument("--source", type=Path, help="unmodified two-file job.json")
    cli.add_argument("--preview", type=Path, help="workshop rendered.json")
    cli.add_argument(
        "--shapes", type=Path, default=ROOT / "work/output/skins/index/all-shapes.json"
    )
    cli.add_argument("--cpp", type=Path)
    cli.add_argument("--render-only", action="store_true")
    args = cli.parse_args()
    if not args.render_only:
        if not all((args.source, args.study, args.preview, args.cpp)):
            cli.error("missing study input")
        if args.output.exists():
            cli.error("use a new output directory")
        make_evidence(
            args.study,
            read(args.source),
            read(args.preview),
            read(args.shapes),
            args.output,
            args.cpp,
        )
    render(args.output)


if __name__ == "__main__":
    main()
