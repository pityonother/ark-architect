"""Bundle the measured native files, source project and paired photo tour. No mod assets."""

from pathlib import Path
import json
import shutil
import sys
import zipfile
import hashlib
import subprocess
from ray_dock_check import check

ROOT = Path(__file__).resolve().parents[1]


def read(p):
    return json.loads(p.read_bytes())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def dump(p, d):
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf8")


def pack(preview, stock, atelier, dest):
    review = read(preview / "review.json")
    assert sha(preview / "WhiteRay-Dock.json") == review["inputSha256"]
    assert (
        review["edit"]["undoMatchesSource"]
        and len(review["edit"]["nativeImports"]) == 4
    )
    info = read(preview / "alignment.json")
    assert (
        sha(atelier / "source.json")
        == sha(stock / "source.json")
        == info["sourceSha256"]
    )
    assert sha(preview / "WhiteRay-Dock.arkwork") == info["projectSha256"]
    assert len(info["parts"]) == 4
    source = read(stock / "source.json")
    a, b = check(stock), check(atelier)
    assert a["native"] and not b["native"]
    for r in (a, b):
        assert all(
            t["presses"] == 1
            and t["repositions"] == 0
            and t["matching"]
            and t["deviation"] == 0
            for t in r["tests"]
        )
        assert all(
            r["totals"][k] == 996
            for k in ("total", "built", "positionOK", "angleOK", "colorsOK")
        )
    assert a["totals"]["model"] == 495 and a["totals"]["bseStored"] == 0
    assert all(t["templates"] == t["accepted"] == 1 for t in b["tests"])
    assert b["totals"]["fullPoseOK"] == 996 and b["totals"]["bseFullPoseOK"] == 30
    dest.mkdir(parents=True, exist_ok=False)
    for name in ("workshop", "atelier", "stock", "四锤", "实测"):
        (dest / name).mkdir()
    for file in [
        "WhiteRay-Dock.arkwork",
        "WhiteRay-Dock.json",
        "构件分区.csv",
        "逐锤备料.csv",
        "皮肤依赖.csv",
    ]:
        shutil.copy2(preview / file, dest / file)
    cells = []
    for idx, (part, ref) in enumerate(zip(source, info["parts"], strict=True)):
        file = ref["file"]
        raw = stock / f"{idx + 1:02}.template"
        goal = dest / "四锤" / file
        shutil.copy2(raw, goal)
        assert sha(raw) == sha(goal)
        ref["sha256"] = sha(goal)
        assert (
            part["template"]
            == read(preview / Path(file).with_suffix(".json"))
            == read(stock / "job.json")["parts"][idx]["template"]
        )
        for e in part["template"]["entries"]:
            if e["structure"].endswith("Floor_Tek_C"):
                x, y = [(e["loc"][k] + n) / 300 for k, n in zip("xy", part["offset"])]
                cells.append([idx, x, y])
    assert len({(x, y) for _, x, y in cells}) == len(cells) == 178
    dump(dest / "alignment.json", info)
    subprocess.run(
        [
            "node",
            "--input-type=module",
            "-e",
            """
import fs from 'node:fs'
import {parseBinary} from './work/exchange/native.js'
import {deepStrictEqual} from 'node:assert'
const [out,job]=process.argv.slice(1)
const parts=JSON.parse(fs.readFileSync(job)).parts
parts.forEach((p,i)=>deepStrictEqual(parseBinary(fs.readFileSync(out+'/0'+(i+1)+'-WhiteRay.template')),p.template))
""",
            str(dest / "四锤"),
            str(stock / "job.json"),
        ],
        check=True,
        cwd=ROOT,
    )
    shots = [
        {k: s[k] for k in ("name", "caption", "eye", "aim", "fov")}
        for s in review["shots"]
    ]
    for kind, trial in [("atelier", atelier), ("stock", stock)]:
        assert read(trial / "native/progress.json")["status"] == "done"
        for ext in ("json", "csv"):
            shutil.copy2(trial / ("grades." + ext), dest / "实测" / (kind + "." + ext))
        for s in shots:
            name = s["name"]
            img = next((trial / "native/photos").glob(name + "0*.png"))
            meta = read(img.with_suffix(".json"))
            assert meta["shown"] == 996 and all(
                meta[k] == s[k] for k in ("eye", "aim", "fov")
            )
            shutil.copy2(img, dest / kind / (name + ".png"))
            if kind == "stock":
                shutil.copy2(
                    preview / (name + ".png"), dest / "workshop" / (name + ".png")
                )
        for name in ("fly", "garden", "underwing"):
            shutil.copy2(
                next((trial / "native/photos").glob(name + "0*.png")),
                dest / kind / (name + ".png"),
            )
    data = dict(
        cells=cells,
        shots=shots,
        labels=[
            "全景",
            "正面",
            "俯瞰",
            "回望",
            "右翼",
            "左翼",
            "天井",
            "厅内",
            "花廊",
            "迎宾梯",
        ],
    )
    html = (
        (ROOT / "tools/ray_dock.html")
        .read_text(encoding="utf8")
        .replace("__DATA__", json.dumps(data, ensure_ascii=False))
    )
    (dest / "index.html").write_text(html, encoding="utf8")
    shutil.copy2(ROOT / "docs/white-ray-dock.md", dest / "施工说明.md")
    with zipfile.ZipFile(
        dest.with_suffix(".zip"), "x", zipfile.ZIP_DEFLATED, compresslevel=4
    ) as z:
        for path in dest.rglob("*"):
            if path.is_file():
                z.write(path, path.relative_to(dest))
    with zipfile.ZipFile(dest.with_suffix(".zip")) as z:
        assert not z.testzip() and all(
            z.read(n) == (dest / n).read_bytes() for n in z.namelist()
        )
        print(len(z.namelist()), dest.with_suffix(".zip"))


if __name__ == "__main__":
    pack(*map(Path, sys.argv[1:]))
