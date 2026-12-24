"""Assemble an offline gallery of the local DevKit camera captures.

python -B tools/cq_pie_gallery.py --require-all
Without --require-all a partial photo session can be reviewed as it arrives.
"""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import quote
from uuid import uuid4

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "work/output/cq-pie/photos"
DEST = ROOT / "outputs/方舟工坊实测/长情群分享/DevKit实景漫游"
INDEX = ROOT / "local-data/collections/changqing-design/index.json"
ORDER = [i for i in range(1, 17) if i != 6]
COVERS = {
    1: "beam",
    2: "under",
    3: "court",
    4: "petals",
    5: "garden",
    7: "rim",
    8: "front",
    9: "flower",
    10: "corner",
    11: "corner",
    12: "rise",
    13: "corner",
    14: "cross",
    15: "angle",
    16: "entry",
}
LABELS = {
    "front": "正面",
    "back": "背面",
    "rear": "后方",
    "side": "侧面",
    "left": "左侧",
    "right": "右侧",
    "corner": "转角",
    "detail": "细部",
    "wide": "远景",
    "overall": "全景",
    "whole": "全景",
    "hero": "主景",
    "iso": "斜俯视",
    "aerial": "鸟瞰",
    "top": "俯视",
    "above": "俯瞰",
    "exterior": "外观",
    "interior": "室内",
    "inside": "内部",
    "room": "室内",
    "gate": "门庭",
    "entry": "入口",
    "entrance": "入口",
    "deck": "露台",
    "hall": "大厅",
    "roof": "屋顶",
    "gallery": "回廊",
    "tower": "塔楼",
    "ground": "地面视角",
    "low": "仰视",
    "below": "下方",
    "under": "仰望",
    "sunset": "夕照",
    "sunrise": "晨光",
    "night": "夜景",
    "dusk": "暮色",
    "dawn": "拂晓",
    "day": "日景",
    "garden": "花园",
    "crown": "顶冠",
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def caption(path, number, planned):
    sidecar = path.with_suffix(".json")
    if sidecar.is_file():
        label = read(sidecar).get("caption")
        if isinstance(label, str) and label.strip():
            return label.strip()
    if planned and planned.get("caption"):
        return planned["caption"]
    stem = re.sub(r"^[\d_\- ]+|[\d_\- ]+$", "", path.stem)
    if re.search("[一-鿿]", stem):
        return stem
    words = re.split(r"[\s_-]+", stem.lower())
    labels = [LABELS[w] for w in words if w in LABELS]
    return " · ".join(labels) or f"机位 {number:02}"


def write_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{uuid4().hex}.part")
    try:
        tmp.write_bytes(data)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def install_photo(src, dest):
    # Use the original PNG bytes for both the slide and its small browser view.
    # A previous export of a different capture must remain accessible.
    data = src.read_bytes()
    with Image.open(BytesIO(data), formats=("PNG",)) as img:
        w, h = img.size
        img.verify()
    out = dest / "原图" / src.parent.name / src.name
    if out.exists() and out.read_bytes() != data:
        out = out.with_name(f"{out.stem}-{sha256(data).hexdigest()[:16]}{out.suffix}")
    if not out.exists():
        write_atomic(out, data)
    if out.read_bytes() != data:
        raise RuntimeError(f"原图核验失败 {out}")
    return {"src": quote(out.relative_to(dest).as_posix()), "w": w, "h": h}


def build(source, dest, require_all=False, camera_order=False):
    source, dest = Path(source).resolve(), Path(dest).resolve()
    if source == dest or dest.is_relative_to(source) or source.is_relative_to(dest):
        raise ValueError("画册输出与截图源目录须分开")
    rows = read(INDEX)["items"]
    if len(rows) != 16 or (rows[5]["n"], rows[7]["n"]) != (1263, 1356):
        raise ValueError("原创改造清单已更换，请重新核对两份 BOSS 台的编号")
    files = {
        i: sorted((source / f"{i:02}").glob("*.png"), key=lambda p: p.name.casefold())
        for i in ORDER
    }
    missing = [i for i in ORDER if not files[i]]
    if len(missing) == len(ORDER) or (require_all and missing):
        raise ValueError(f"缺少 DevKit 实景截图 {missing}")
    plan = source.parent / "angles.json"
    angles = read(plan) if plan.is_file() else {}
    entries = []
    for i, photos in files.items():
        if not photos:
            continue
        row = rows[i - 1]
        title, _, base = row["title"].partition(" · ")
        if i == 8:
            base = "BOSS 台合一"
        cameras = angles.get(f"{i:02}", [])

        def camera(p):
            # UE may append a counter to the requested capture filename.
            return next(
                (
                    s
                    for s in cameras
                    if re.fullmatch(re.escape(s["name"]) + r"[_\-]?\d*", p.stem, re.I)
                ),
                None,
            )

        if camera_order and cameras:

            def priority(p):
                v = camera(p)
                if v and v["name"] == f"{i:02}-{COVERS[i]}":
                    return -1
                return cameras.index(v) if v else len(cameras)

            photos.sort(key=priority)
        frames = [
            dict(install_photo(p, dest), caption=caption(p, j, camera(p)))
            for j, p in enumerate(photos, 1)
        ]
        entries.append(
            dict(id=f"{i:02}", title=title, base=base, count=row["n"], shots=frames)
        )
    page = Path(__file__).with_suffix(".html").read_text(encoding="utf-8-sig")
    if page.count("@@ALBUM@@") != 1:
        raise ValueError("缺少画册数据位置")
    data = json.dumps(entries, ensure_ascii=False, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    write_atomic(dest / "index.html", page.replace("@@ALBUM@@", data).encode())
    print(dest / "index.html")
    print(
        f"{len(entries)} 组 / {sum(len(e['shots']) for e in entries)} 张原图，已逐张核验"
    )
    if missing:
        print("未拍摄", missing)
    return entries


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--photos", type=Path, default=SOURCE)
    cli.add_argument("--dest", type=Path, default=DEST)
    cli.add_argument("--require-all", action="store_true")
    cli.add_argument(
        "--camera-order", action="store_true", help="按 angles.json 的机位顺序展示"
    )
    args = cli.parse_args()
    build(args.photos, args.dest, args.require_all, args.camera_order)
