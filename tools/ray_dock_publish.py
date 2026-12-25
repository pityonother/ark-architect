"""Collect the editable White Ray and one stock-format file per construction pass.

python -B -X utf8 tools/ray_dock_publish.py work/output/ray-dock/prototype/source.json --out work/output/ray-preview/sample

The input contains the ordinary workshop skins, never the temporary PIE theme.
Rendering uses a disposable workshop profile. No installation or DevKit access.
"""

import argparse
from collections import Counter
from copy import deepcopy
import csv
from hashlib import sha256
from html import escape
import json
import math
from pathlib import Path
import re
import subprocess
import tempfile
import time

import manta_review as review

ROOT = review.ROOT
WORK = ROOT / "work"
TITLE = "逐潮 · 云海白鳐 · 栈桥版"
MODEL = "WhiteRay-Dock"
VIEWS = [
    review.angle("hero", "云海白鳐 · 振翼", [7960, 12650, 9030], [700, -1420, 950], 50),
    review.angle("front", "两翼与环廊", [0, 15750, 4280], [0, 80, 1050], 54),
    review.angle("top", "双翼与长桥的轮廓", [0, -3210, 18180], [0, -3209, 950], 66),
    review.angle(
        "tail", "从栈桥回望潮汐厅", [-7910, -15800, 11000], [-1290, -2980, 770], 56
    ),
    review.angle("wing", "顺着右翼看向海冠", [8440, 4740, 4930], [2670, -460, 935], 69),
    review.angle("west", "左翼连接潮汐厅", [-3930, 3910, 2250], [-1670, -90, 1220], 60),
    review.angle("court", "天井上方", [1820, -3190, 4140], [0, 0, 1570], 64),
    review.angle("inside", "环廊下的天光", [248, -714, 1110], [-205, 140, 1360], 91),
    review.angle("arrival", "穿过听潮尾廊", [0, -7890, 1103], [0, -4380, 1160], 81),
    review.angle("span", "迎宾台与桥墩", [1960, -11150, 2130], [0, -6900, 730], 70),
]


ENCODE = """
import {readFileSync,writeFileSync} from 'node:fs'
import {join} from 'node:path'
import {deepStrictEqual} from 'node:assert'
import {parseBinary} from './exchange/native.js'
import {encodeNative} from './exchange/writer.js'
import {parseTemplate, stringifyTemplate} from './exchange/exchange.js'
const [out,model,...labels]=process.argv.slice(1)
const read=name=>readFileSync(join(out,name),'utf8')
const merged=JSON.parse(read(model+'.arkwork'))
deepStrictEqual(parseTemplate(merged.templateText),parseTemplate(read(model+'.json')))
for (const base of labels) {
  const t=parseTemplate(read(base+'.json'))
  const file=join(out,base+'.template')
  writeFileSync(file,encodeNative(t),{flag:'wx'})
  deepStrictEqual(parseBinary(readFileSync(file)),t)
  deepStrictEqual(parseTemplate(stringifyTemplate(t)),t)
}
"""


def dump(path, data):
    path.write_text(
        json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")),
        encoding="utf-8",
    )


def table(path, fields, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(fields)
        w.writerows(rows)


def checksum(path):
    return sha256(path.read_bytes()).hexdigest()


def valid_part(part):
    t = part["template"]
    n = len(t["entries"])
    if not 1 <= n <= 2000 or n != len(part["ids"]) or n != len(part["zones"]):
        raise ValueError(f"{t['name']} 的件数、分区或编号不匹配")
    if not all(type(i) is int and i >= 0 for i in part["ids"]):
        raise ValueError("构件编号必须是非负整数")
    delta = part["offset"]
    if len(delta) != 3 or not all(math.isfinite(k) for k in delta):
        raise ValueError("分段原点需要三个有限坐标")
    for i, e in enumerate(t["entries"], 1):
        if any(abs(e["loc"][k]) > lim for k, lim in zip("xyz", (4500, 4500, 6000))):
            raise ValueError(f"{t['name']} 的第 {i} 件超出相对范围")
        if e["skin"].startswith("/ArchitectAtelier/") or (
            e["skinId"] == 2 and e["skinVariant"] == 7301
        ):
            raise ValueError(f"{t['name']} 的第 {i} 件仍引用临时主题")


def prepare(path, out, *, description=None):
    raw = path.read_bytes()
    source = json.loads(raw)
    parts = source["parts"] if isinstance(source, dict) else source
    if not isinstance(parts, list) or not parts:
        raise ValueError("缺少分段数组")
    catalog = {}
    for file in (WORK / "snap/catalog.json", WORK / "output/skins/snap/catalog.json"):
        catalog.update(json.loads(file.read_bytes())["classes"])
    skin_db = json.loads((WORK / "output/skins/index/all-catalog.json").read_bytes())
    groups = {(r["id"], r["cid"]): r for r in skin_db["sets"]}
    summaries, by_id, all_refs, item_names, supply, skins = [], {}, [], {}, [], []
    for order, part in enumerate(parts, 1):
        valid_part(part)
        t, delta = part["template"], part["offset"]
        label = f"{order:02d}-WhiteRay"
        items = Counter()
        themes = Counter()
        for local, (seq, zone, e) in enumerate(
            zip(part["ids"], part["zones"], t["entries"], strict=True), 1
        ):
            if seq in by_id:
                raise ValueError(f"重复全局编号 {seq}")
            g = deepcopy(e)
            for k, off in zip("xyz", delta):
                g["loc"][k] += off
                if abs(g["loc"][k] - off - e["loc"][k]) > 1e-7:
                    raise ValueError(f"分段坐标无法复原 {seq}")
            by_id[seq] = (g, order, local, zone)
            detail = catalog[e["structure"]]
            item = detail["item"]
            if not item:
                raise ValueError(f"未识别成品件 {e['structure']}")
            item_names[item] = detail.get("itemZh") or detail["zh"]
            items[item] += 1
            if e["skin"] != "None":
                themes[e["skinId"], e["skinVariant"]] += 1
        anchors = [part["ids"][i] for i in t["snapOverrides"]]
        all_refs.extend(anchors)
        summaries.append(
            dict(
                file=label + ".template",
                name=t["name"],
                count=len(t["entries"]),
                offset=delta,
                ids=part["ids"],
                snapIds=anchors,
                snapLocations=[by_id[i][0]["loc"] for i in anchors],
            )
        )
        supply.append(items)
        skins.append(themes)

    ids = sorted(by_id)
    index = {i: j for j, i in enumerate(ids)}
    merged = dict(
        dataVersion=1,
        name=TITLE,
        creator=parts[0]["template"]["creator"],
        description=description or "沿长桥进入潮汐厅，向左右展开白瓷双翼。全景工程可逐件编辑，游戏施工请使用配套的分段模板。",
        miscData="",
        snapOverrides=[index[i] for i in all_refs],
        entries=[by_id[i][0] for i in ids],
    )
    for rec, part in zip(summaries, parts, strict=True):
        dump(out / Path(rec["file"]).with_suffix(".json"), part["template"])
        rec["workshopAnchors"] = [index[i] + 1 for i in rec["snapIds"]]
    mfile = out / (MODEL + ".json")
    dump(mfile, merged)
    archive = dict(
        arkArchitect=1,
        locked=[],
        ref=-1,
        survey=dict(layers=[]),
        templateText=mfile.read_text(encoding="utf-8"),
    )
    dump(out / (MODEL + ".arkwork"), archive)
    subprocess.run(
        [
            "node",
            "--input-type=module",
            "-e",
            ENCODE,
            str(out),
            MODEL,
            *(Path(r["file"]).stem for r in summaries),
        ],
        cwd=WORK,
        check=True,
    )
    for s in summaries:
        s["sha256"] = checksum(out / s["file"])
        s["nativeRoundtrip"] = True
    rows = []
    for seq in ids:
        e, stage, local, zone = by_id[seq]
        label = catalog[e["structure"]]["zh"]
        rows.append(
            [
                index[seq] + 1,
                seq,
                stage,
                local,
                zone,
                label,
                e["structure"].split(".")[-1],
                *(e["loc"][k] for k in "xyz"),
                *(e["rot"][k] for k in ("pitch", "yaw", "roll")),
                e["skinId"],
                e["skinVariant"],
                " / ".join(e["skinData"]["stringParams"]),
                *(e["colors"] + [""] * (6 - len(e["colors"]))),
            ]
        )
    table(
        out / "构件分区.csv",
        [
            "工程序号",
            "原始ID（0起）",
            "锤次",
            "段内序号",
            "区域",
            "构件",
            "建筑类",
            "X (cm)",
            "Y (cm)",
            "Z (cm)",
            "Pitch",
            "Yaw",
            "Roll",
            "模组编号",
            "主题",
            "皮肤参数",
            *(f"染区{i}" for i in range(1, 7)),
        ],
        rows,
    )
    labels = [f"{n:02d} {r['name']}" for n, r in enumerate(summaries, 1)]
    counts = sum(supply, Counter())
    if sum(counts.values()) != len(ids):
        raise ValueError("成品件统计数量不符")
    table(
        out / "逐锤备料.csv",
        ["成品件", *labels, "合计", "物品类"],
        [
            [item_names[k], *(a[k] for a in supply), n, k]
            for k, n in counts.most_common()
        ]
        + [["全部", *(sum(a.values()) for a in supply), len(ids), ""]],
    )
    table(
        out / "皮肤依赖.csv",
        ["模组编号", "皮肤编号", "资源包", "本机文件号", *labels, "合计"],
        [
            [
                *pair,
                groups.get(pair, {}).get("plugin", ""),
                groups.get(pair, {}).get("version", ""),
                *(a[pair] for a in skins),
                n,
            ]
            for pair, n in sum(skins, Counter()).most_common()
        ],
    )
    result = dict(
        sourceSha256=sha256(raw).hexdigest(),
        projectSha256=checksum(out / (MODEL + ".arkwork")),
        count=len(ids),
        units="cm",
        parts=summaries,
        totalSkins=sum(sum(x.values()) for x in skins),
        note="offset 加到段内坐标即工程全局坐标。ids 和 snapIds 从 0 开始，workshopAnchors 为工程中从 1 开始的序号。",
    )
    review.write(out / "alignment.json", result)
    return result


def guide(info, out, report):
    lines = [
        f"# {TITLE}",
        "",
        f"共 {info['count']:,} 件。用工坊打开 `{MODEL}.arkwork` 进行全景编辑。所有构件均可选中。"
        "游戏中按下表顺序分段导入，每一段的 JSON 与同名模板二选一。",
        "",
        "| 文件 | 分区 | 件数 | 全景对位件序号 |",
        "|---|---|---:|---|",
    ]
    for n, p in enumerate(info["parts"]):
        anchor = "、".join(map(str, p["workshopAnchors"])) or (
            "首段自由落点" if n == 0 else "自动选择"
        )
        lines.append(f"| `{p['file']}` | {p['name']} | {p['count']} | {anchor} |")
    lines += [
        "",
        "请在平坦开阔地面预留双翼和长桥的空间。保持各段朝向一致，检查接缝后再确认。",
        "成品按实际放置物品类汇总在 `逐锤备料.csv`，不含染料。构件的六个染区、变体及缩放参数见 `构件分区.csv`。",
        "",
        "各段保留原皮肤引用，依赖见 `皮肤依赖.csv`。本包不包含模组资源。混用多个皮肤系列时，游戏自动套用结果可能与工坊预览不同。",
        "本次导出已逐件核对模板编码与回读。吸附、施工、完工套皮和服务器兼容性请分别参考对应版本实测。",
    ]
    if report:
        lines += ["", f"[浏览 {len(report['shots'])} 张工坊实景预览](index.html)"]
    (out / "读我.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if not report:
        return
    scene = report["scene"]
    cards = []
    for i, shot in enumerate(report["shots"], 1):
        img, caption = escape(shot["file"]), escape(shot["caption"])
        cards.append(
            f'<figure><a href="{img}" target="_blank"><img loading="lazy" src="{img}" alt="{caption}"></a>'
            f"<figcaption><b>{i:02}</b>{caption}</figcaption></figure>"
        )
    html = f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{TITLE} · 工坊相册</title>
<style>
body{{background:#081e26;color:#f4efe1;margin:4vw auto;max-width:1520px;padding:0 4vw;font:16px/1.6 system-ui}}
header,b{{color:#88d8d0;letter-spacing:.14em;font-weight:500}}
h1{{font:500 clamp(28px,4.4vw,62px)/1.4 serif;margin:.2em 0}}
p{{color:#b9cece}}main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,500px),1fr));gap:2vw}}
figure{{margin:0}}figure:first-child{{grid-column:1/-1}}img{{display:block;width:100%;border-radius:5px}}
figcaption{{margin:.7em 0 1em}}b{{padding-right:1.25em}}a{{color:#b5e7db;text-underline-offset:5px}}
</style><header>ARK ARCHITECT　/　工坊原创</header>
<h1>{TITLE}</h1><p>{info["count"]:,} 件建筑　·　{len(info["parts"])} 份模板　·　
{scene["rendered"]:,} / {scene["total"]:,} 件皮肤已显示　·　{scene["partial"]:,} 件部分预览</p>
<p>工坊拍摄，点击照片查看原图。<a href="{MODEL}.arkwork">打开可编辑工程</a>　<a href="读我.md">分段说明</a></p>
<main>{"".join(cards)}</main></html>"""
    (out / "index.html").write_text(html, encoding="utf-8")


def verify_edit(args, info):
    """Open the assembled archive and the original-skin hammer files through the UI."""
    from group_templates import editor, sync_playwright, tempdir, wait_for
    from manta_smoke import FRAME, readback

    with (
        tempdir() as td,
        sync_playwright() as pw,
        editor(pw, td, "--empty", exe=args.exe) as (_, page, errors),
    ):
        page.set_viewport_size({"width": 1760, "height": 1080})

        def open_checked(name):
            f = args.out / name
            want = json.loads(f.with_suffix(".json").read_bytes())
            page.locator("#open").click()
            page.locator("#skImport").check()
            page.locator("#file").set_input_files(f)
            page.locator("#dialog").wait_for(state="hidden", timeout=90000)
            wait_for(lambda: page.evaluate(review.READY), 120)
            page.wait_for_timeout(550)
            if readback(page) != want or errors:
                raise ValueError(("界面回读与原稿不同", name, errors[:3]))
            return want

        original = open_checked(MODEL + ".arkwork")
        index, x, y = page.evaluate(FRAME)["pick"]
        page.mouse.click(x, y)
        page.locator("#flip").click()
        updated = readback(page)
        e = updated["entries"][index]
        e["bIsFlipped"] = not e["bIsFlipped"]
        if updated != original:
            raise ValueError("未能单独翻转选中的构件")
        page.locator("#undo").click()
        wait_for(lambda: page.evaluate(review.READY), 60)
        if readback(page) != original or errors:
            raise ValueError(("撤销后工程未完整恢复", errors[:3]))
        for part in info["parts"]:
            open_checked(part["file"])
        print(
            "Workshop verified edit, undo and",
            len(info["parts"]),
            "native imports",
            flush=True,
        )
        return dict(
            editedPiece=index + 1,
            undoMatchesSource=True,
            nativeImports=[p["file"] for p in info["parts"]],
        )


def main(argv=None, *, description=None):
    global TITLE, MODEL
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--luna", action="store_true", help="按霁月版命名，单独保留栈桥原稿")
    ap.add_argument("source", type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--exe", type=Path, default=review.EXE)
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--light", choices=["studio", "day", "night"], default="studio")
    ap.add_argument("--angles", type=Path)
    ap.add_argument("--only", nargs="+")
    ap.add_argument("--no-photos", action="store_true")
    ap.add_argument(
        "--verify-edit",
        action="store_true",
        help="Additionally open, edit and undo in a disposable UI profile.",
    )
    args = ap.parse_args(argv)
    if args.luna:
        TITLE, MODEL = "逐潮 · 云海白鳐 · 霁月版", "WhiteRay-Luna"
    if args.verify_edit and args.no_photos:
        ap.error("界面核对需要启用预览")
    if not re.fullmatch(r"[0-9]{3,4}x[0-9]{3,4}", args.size):
        ap.error("尺寸示例 1920x1080")
    args.size = tuple(map(int, args.size.split("x")))
    args.out = args.out.resolve()
    args.source = args.source.resolve(strict=True)
    if args.out.exists() and any(args.out.iterdir()):
        ap.error("输出目录已有文件。请另选空目录以保留之前的版本。")
    args.out.mkdir(parents=True, exist_ok=True)
    summary = prepare(args.source, args.out, description=description)
    print(
        "Checked",
        summary["count"],
        "entries,",
        len(summary["parts"]),
        "templates",
        flush=True,
    )
    report = None
    if not args.no_photos:
        views = review.cameras(
            json.loads(args.angles.read_bytes()) if args.angles else VIEWS, args.only
        )
        args.input = args.out / (MODEL + ".json")
        args.exe = args.exe.resolve(strict=True)
        args.allow_missing = False
        scratch = WORK / "output/ray-preview"
        scratch.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch, prefix="dock-profile-") as tmp:
            original = tempfile.tempdir
            try:
                tempfile.tempdir = tmp
                report = review.render(args, views)
                if args.verify_edit:
                    report["edit"] = verify_edit(args, summary)
            finally:
                tempfile.tempdir = original
                # WebView2 releases its per-run profile just after the host exits.
                time.sleep(1)
        cover = args.out / "WhiteRay.jpg"
        if cover.is_file():
            cover.rename(args.out / (MODEL + ".jpg"))
        if (
            report["scene"]["count"] != summary["count"]
            or report["scene"]["rendered"] != summary["totalSkins"]
        ):
            raise ValueError("工坊显示数量不符")
        review.write(args.out / "review.json", report)
    guide(summary, args.out, report)
    if checksum(args.source) != summary["sourceSha256"]:
        raise ValueError("导出中原始数据发生变化，请重新导出")
    print("Verified", args.out)


if __name__ == "__main__":
    main()
