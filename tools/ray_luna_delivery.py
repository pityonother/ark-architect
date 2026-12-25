"""Assemble the independent White Ray moonlit edition from completed, matching trials."""

from pathlib import Path
import sys
import json
import zipfile
import shutil
from ray_dock_delivery import ROOT, dump, read, sha
from ray_dock_check import check

CAPTIONS = {
    "bloom": "从两株樱树之间看金莲，穿过光环还能看到天井里的地面旋纹。",
    "silk": "两把吊椅、一对青花瓶和一朵银白莲花。转过身就是玻璃窗外的海。",
    "spray": "从西翼背后回望。金色的翼缘越过低谷，沿着最外侧的陡坡扬起。",
    "oculus": "走到莲花下方，仰望金色花瓣与整圈光环。中央支柱托住一块独立顶板。",
    "hero": "白鳐迎面浮起。金边勾出前缘，背后的青线一直收到翼尖。",
    "front": "顺着金弦看过去，坡面逐级降低，又从外侧卷起。旧栈桥的支柱还在双翼下方。",
    "top": "从正上方向下看，四段在中轴交会。桥面两侧的花床左右交替。",
    "tail": "绕到尾桥上空，五道月洞依次指向天井里的金莲。",
    "fly": "掠过翼尖，前庭的双环渐渐和屋冠重叠。",
    "crown": "二十四道白色短肋围住露天天井，四株樱树把花影投在白瓷上。",
    "disc": "从金莲的一侧看，屋顶的光环像一圈细细的日晷。",
    "court": "面向大海的观景席藏在两对圆弧之间，低处留出赏花的位置。",
    "entry": "从长廊走进来，彩釉柱与上方的白色斜光分成两层。",
    "floor": "十六枚金青三角绕着柱脚铺开，玻璃地板映出第二层纹样。",
    "glass": "东翼临海。米白长椅、两把青椅和玻璃桌围住一块浅色织毯。",
    "lotus": "茶室另一端降低了座面，金框吊椅旁放一朵银白的莲花。",
    "bed": "西翼用深蓝和金色。两张躺榻朝向落地玻璃，床边各留一盏琉璃灯。",
    "star": "地面的星轨在月椅之间展开。夜里，低处的青光更靠近脚边。",
    "wing": "翼缘每半格重新取一次方向，饰带跟着坡面的起落收束。",
    "garden": "樱树与绣球围在翼根，留一圈空白给树影。",
    "belly": "下到翼面之下，能看见栈桥版保留的支撑柱和落地基础。",
    "road": "桥身沿着一条直线延伸，花床与月洞给路程分段。",
    "steps": "从低处抵达迎宾台。登上最后一阶，两侧的莲花之后就是长廊。",
    "arrival": "站在廊心看过去，门洞、灯和地板反光叠成一串圆月。",
    "iris": "在一侧停步，贴近桥面看花枝、灯座和镶在路边的水晶。",
    "loft": "沿着尾桥回望，天井上方的金色光环正好露出屋脊。",
    "tide": "贴近西翼，轮廓上的短光带从视野边缘连到樱庭。",
    "bower": "从海面一侧望向前庭，金青两道弧线围住观景席。",
    "portal": "对正中轴，中央的支柱穿过旋纹石坪，直上悬莲。",
    "crescent": "剪影里只留下月冠、两处樱庭和前庭卷角。",
}


def same_skeleton(source, old):
    rows = []
    for a, b in zip(source, old, strict=True):
        n = len(b["template"]["entries"])
        assert a["template"]["entries"][:n] == b["template"]["entries"]
        assert a["zones"][:n] == b["zones"]
        assert a["offset"] == b["offset"]
        assert a["template"]["snapOverrides"] == b["template"]["snapOverrides"]
        rows.append(
            dict(
                name=a["template"]["name"],
                unchanged=n,
                added=len(a["ids"]) - n,
                offset=a["offset"],
            )
        )
    assert sum(r["unchanged"] for r in rows) == 996
    return rows


def archive(dest, file, files):
    with zipfile.ZipFile(file, "x", zipfile.ZIP_DEFLATED, compresslevel=4) as z:
        for path in sorted(files):
            if path.is_file():
                z.write(path, path.relative_to(dest))
    with zipfile.ZipFile(file) as z:
        assert not z.testzip()
        assert all(z.read(k) == (dest / k).read_bytes() for k in z.namelist())
        print(file, len(z.namelist()), file.stat().st_size)


def gather(preview, trial, stock):
    info = read(preview / "alignment.json")
    review = read(preview / "review.json")
    source = read(trial / "source.json")
    assert (
        sha(trial / "source.json") == info["sourceSha256"] == sha(stock / "source.json")
    )
    assert sha(preview / "WhiteRay-Luna.arkwork") == info["projectSha256"]
    assert sha(preview / "WhiteRay-Luna.json") == review["inputSha256"]
    assert (
        review["edit"]["undoMatchesSource"]
        and len(review["edit"]["nativeImports"]) == 4
    )
    baseline = ROOT / "work/output/manta-pie/rayDock1/full2/source.json"
    retained = same_skeleton(source, read(baseline))
    assert [p["count"] for p in info["parts"]] == [len(p["ids"]) for p in source]
    scene = review["scene"]
    count = info["count"]
    assert count == scene["rendered"] == scene["count"] and not scene["partial"]
    data = dict(count=count, decor=scene["boxes"], bse=scene["bse"], frames=[])
    a, b = check(trial), check(stock)
    assert not a["native"] and b["native"]
    for measured in (a, b):
        assert all(
            t["presses"] == 1
            and not t["repositions"]
            and t["matching"]
            and t["deviation"] == 0
            for t in measured["tests"]
        )
        assert all(
            measured["totals"][k] == count
            for k in ("total", "built", "classOK", "positionOK", "angleOK", "colorsOK")
        )
    assert all(t["templates"] == t["accepted"] == 1 for t in a["tests"])
    assert all(
        a["totals"][k] == count
        for k in ("model", "themeOK", "vrtOK", "fullPoseOK", "visible", "actorScaleOK")
    )
    assert a["totals"]["bseFullPoseOK"] == a["totals"]["bseStored"] == data["bse"]
    cams, captures = [], {}
    for shots in [trial / "native", trial / "detail", trial / "moon"]:
        p = read(shots / "progress.json")
        assert p["status"] == "done" and p["restored"]
        lighting = read(shots / "lighting.json")
        assert lighting["temporary"] and lighting["origin"] == a["tests"][0]["origin"]
        if shots.name == "moon":
            assert lighting["gain"] == 0
            moon = {s["name"]: s for s in lighting["views"]}
            assert set(moon) == {"hero", "front", "crown", "wing", "arrival"}
        else:
            for s in lighting["views"]:
                cams.append(s)
                captures[s["name"]] = shots
    assert len(cams) == len(review["shots"]) == len(set(s["name"] for s in cams))
    files = []
    for s, v in zip(cams, review["shots"], strict=True):
        k = s["name"]
        shots = captures[k]
        assert all(s[key] == v[key] for key in ("name", "eye", "aim", "fov", "caption"))
        files.append((preview / (k + ".png"), "workshop/" + k + ".png"))
        for folder, tag in [("photos", "day"), ("night", "night")]:
            (img,) = (shots / folder).glob(k + "0*.png")
            meta = read(img.with_suffix(".json"))
            assert meta["shown"] == count and all(
                s[q] == meta[q] for q in ("name", "eye", "aim", "fov")
            )
            files.append((img, tag + "/" + k + ".png"))
        if k in moon:
            assert moon[k] == s
            (img,) = (trial / "moon/night").glob(k + "0*.png")
            meta = read(img.with_suffix(".json"))
            assert meta["shown"] == count and all(
                s[q] == meta[q] for q in ("name", "eye", "aim", "fov")
            )
            files.append((img, "moon/" + k + ".png"))
        data["frames"].append(
            dict(
                id=k,
                title=s["caption"] if k != "lotus" else "白莲茶席",
                caption=CAPTIONS[k],
                moon=k in moon,
            )
        )
    # Keep the views of the same place together, even when taken as a detail pass.
    order = "hero front top tail fly wing spray tide crescent garden crown bloom disc oculus court bower entry portal floor glass silk lotus bed star belly road steps arrival iris loft".split()
    assert set(order) == set(captures)
    data["frames"].sort(key=lambda r: order.index(r["id"]))
    status = read(stock / "native/progress.json")
    assert status["status"] == "done" and status["restored"]
    for s in read(stock / "native/lighting.json")["views"]:
        name = s["name"]
        assert s in cams
        for folder, tag in [("photos", "日景"), ("night", "夜景")]:
            (file,) = (stock / "native" / folder).glob(name + "0*.png")
            meta = read(file.with_suffix(".json"))
            assert meta["shown"] == count and all(
                s[q] == meta[q] for q in ("eye", "aim", "fov")
            )
            files.append((file, "实测/原模组对照/" + name + "-" + tag + ".png"))
    return data, files, dict(baselineSha256=sha(baseline), retained=retained), info


def pack(preview, trial, stock, dest):
    data, files, retained, info = gather(preview, trial, stock)
    dest.mkdir(parents=True, exist_ok=False)
    for name in ("day", "night", "moon", "workshop", "四锤", "实测"):
        (dest / name).mkdir()
    for src, file in files:
        (dest / file).parent.mkdir(exist_ok=True)
        shutil.copy2(src, dest / file)
    for file in [
        "WhiteRay-Luna.arkwork",
        "WhiteRay-Luna.json",
        "构件分区.csv",
        "逐锤备料.csv",
        "皮肤依赖.csv",
    ]:
        shutil.copy2(preview / file, dest / file)
    dump(dest / "实测/骨架.json", retained)
    for name, run in [("统一主题", trial), ("原模组", stock)]:
        for ext in (".json", ".csv"):
            shutil.copy2(run / ("grades" + ext), dest / "实测" / (name + ext))
    dump(
        dest / "实测/摄影机与灯光.json",
        {k: read(trial / k / "lighting.json") for k in ("native", "detail", "moon")},
    )
    dump(dest / "实测/工坊核对.json", read(preview / "review.json"))
    reread = read(trial / (preview.name + "-audit.json"))
    dump(dest / "实测/DevKit回读.json", reread)
    originals = read(stock / "job.json")["parts"]
    for part, q, record in zip(info["parts"], reread, originals, strict=True):
        f = part["file"]
        assert q["file"] == f and q["count"] == part["count"] and q["rawMatch"]
        assert not q["invalidStructures"] and not q["invalidSkins"]
        assert sha(preview / f) == part["sha256"]
        assert read((preview / f).with_suffix(".json")) == record["template"]
        shutil.copy2(preview / f, dest / "四锤" / f)
        shutil.copy2(
            (preview / f).with_suffix(".json"), (dest / "四锤" / f).with_suffix(".json")
        )
    dump(dest / "alignment.json", info)
    html = (ROOT / "tools/ray_luna.html").read_text("utf8")
    assert html.count("__GALLERY__") == 1
    (dest / "index.html").write_text(
        html.replace(
            "__GALLERY__", json.dumps(data, ensure_ascii=False).replace("<", r"\u003c")
        ),
        encoding="utf8",
    )
    shutil.copy2(ROOT / "docs/white-ray-luna.md", dest / "施工说明.md")
    archive(dest, dest.with_suffix(".zip"), dest.rglob("*"))
    archive(
        dest,
        dest.with_name(dest.name + "-四锤.zip"),
        [
            *(dest / "四锤").glob("*.template"),
            *dest.glob("*.csv"),
            dest / "施工说明.md",
            dest / "alignment.json",
        ],
    )


if __name__ == "__main__":
    pack(*map(Path, sys.argv[1:]))
