"""Photograph a template in a disposable profile of the installed ARK Architect.

python -B tools/manta_review.py
python -B tools/manta_review.py --write-angles work/output/manta/cameras.json
python -B tools/manta_review.py --angles work/output/manta/cameras.json --only hero top

Cameras use UE centimetres and horizontal FOV in degrees. No DevKit or save game
is opened. The model, skins, dyes, textures and lighting come from the workshop.
"""

import argparse
from hashlib import sha256
from html import escape
import json
import math
from pathlib import Path
import re
import struct

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "work/output/manta"
EXE = ROOT / "outputs/ARK-Architect-V2/ARK Architect.exe"


def angle(name, caption, eye, aim, fov):
    return dict(name=name, caption=caption, eye=eye, aim=aim, fov=fov)


DEFAULTS = json.loads((ROOT / "work/desktop/white-ray.json").read_bytes())


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def cameras(data, only=None):
    if isinstance(data, dict):
        data = data.get("angles", data.get("shots"))
    if not isinstance(data, list) or not data:
        raise ValueError("机位 JSON 应为非空数组")
    names, result = set(), []
    for item in data:
        name = item["name"]
        if not re.fullmatch(r"[\w-]{1,72}", name) or name.casefold() in names:
            raise ValueError(f"每个机位需使用唯一的安全文件名 {name!r}")
        names.add(name.casefold())
        if only and name not in only:
            continue
        eye, aim = item["eye"], item["aim"]
        for point in [eye, aim]:
            if len(point) != 3 or not all(math.isfinite(v) for v in point):
                raise ValueError(f"{name} 需要 UE XYZ 厘米坐标")
        fov = float(item["fov"])
        if not 1 < fov < 169 or not 30 <= math.dist(eye, aim) <= 120000:
            raise ValueError(f"{name} 的视角或距离超出范围")
        result.append(angle(name, item.get("caption", name), eye, aim, fov))
    if only and set(only) != {v["name"] for v in result}:
        raise ValueError(f"找不到指定机位，可选 {sorted(names)}")
    return result


READBACK = """()=>{
 const v=arkAssets.testView,lib=v.appearances.lib,rows=v.rows.filter(Boolean)
 const xyz=p=>[p.x,p.z,p.y]
 const result={count:rows.length, ...lib.summary(rows.map(r=>r.e)), rendered:0,
  partial:0, painted:0, bse:0, missingSkins:[], missingModels:[], sources:{},
  bounds:[xyz(v.bounds.min),xyz(v.bounds.max)], preset:v.surfaces.preset}
 for(const {e,p,i} of rows){
  if(e.colors?.some(Boolean))result.painted++
  if(e.skinData?.stringParams?.some(x=>x.startsWith('BSE^')))result.bse++
  if(p.startsWith('@skin/')){
    const a=lib.resolve(e)
    if(!a)throw Error('Unresolved appearance at '+(i+1))
    result.rendered++
    if(a.partial)result.partial++
    const key=lib.sets[a.s].plugin
    result.sources[key]=(result.sources[key]||0)+1
  }else{
    if(e.skin&&e.skin!=='None'&&!lib.protected(e))result.missingSkins.push(i+1)
    if(!v.data.meshes[p])result.missingModels.push(i+1)
  }
 }
 return result
}"""

PHOTO = """({eye,aim,fov})=>{
 const v=arkAssets.testView
 const vfov=Math.atan(Math.tan(fov*Math.PI/360)/v.aspect)*360/Math.PI
 v.motion?.stop(false)
 v.visit(eye,aim,vfov)
 v.draw(true)
 v.render()
 const xyz=p=>[p.x,p.z,p.y]
 const c=v.cam
 c.updateMatrixWorld()
 let centers=0
 const t=c.position.clone()
 for(const r of v.rows){
   if(!r)continue
   r.box.getCenter(t).project(c)
   if(Math.abs(t.x)<=1 && Math.abs(t.y)<=1 && Math.abs(t.z)<=1)centers++
 }
 return {eye:xyz(c.position),aim:xyz(v.controls.target),verticalFov:c.fov,aspect:c.aspect,
   centersInFrame:centers, rows:v.rows.filter(Boolean).length}
}"""

READY = """()=>{const v=arkAssets.testView
 return v.canvas.dataset.pending==='0'&&!v.surfaces.pending&&!v.motion?.moving}"""

CHECK = """()=>{
 const v=arkAssets.testView
 v.render()
 return {failures:[v.appearances.failures,v.surfaces.failures,+v.canvas.dataset.failures],
   pending:v.surfaces.pending, lost:v.r.getContext().isContextLost(),
   quality:v.surfaces.quality&&!v.wire&&!v.pieceColors&&v.appearances.enabled,
   triangles:v.r.info.render.triangles}
}"""


def render(args, views):
    from group_templates import editor, tempdir, sync_playwright, wait_for

    raw = args.input.read_bytes()
    model = json.loads(raw)
    count = len(model["entries"])
    if not count:
        raise ValueError("工程为空")
    w, h = args.size
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    report = dict(
        title=model["name"],
        inputSha256=sha256(raw).hexdigest(),
        size=[w, h],
        light=args.light,
        engine="ARK Architect / WebView2",
        shots=[],
    )
    with (
        tempdir() as td,
        sync_playwright() as pw,
        editor(pw, td, "--empty", exe=args.exe) as (_, page, errors),
    ):
        page.set_viewport_size({"width": w + 380, "height": max(930, h + 154)})
        page.locator("#grid").click()
        page.locator("#open").click()
        page.locator("#skImport").check()
        page.locator("#file").set_input_files(args.input)
        page.locator("#dialog").wait_for(state="hidden", timeout=90000)
        page.mouse.move(w + 352, h + 119)
        if args.light != "studio":
            page.evaluate("id=>document.getElementById(id).click()", args.light)
        wait_for(
            lambda: page.evaluate(
                "k=>arkAssets.testView.surfaces.preset===k", args.light
            ),
            45,
        )
        stage = (
            "body #stage{position:fixed!important;top:40px;left:250px;z-index:20;"
            f"width:{w}px!important;height:{h}px!important;" + "}"
            "body #stage>*:not(canvas){visibility:hidden!important}"
            "#world{width:100%!important;height:100%!important}"
        )
        page.add_style_tag(content=stage)
        page.evaluate("""()=>{const v=arkAssets.testView
          v.motion?.stop(false); v.r.setPixelRatio(1)
          v.grid.visible=false;v.highlight(new Set(),-1)
          v.measure();v.draw(true);v.render()
        }""")
        wait_for(lambda: page.evaluate(READY), 120)
        page.wait_for_timeout(550)
        saved = page.evaluate(
            "()=>JSON.parse(localStorage.getItem('ark-architect:local:1')).templateText"
        )
        if json.loads(saved) != model:
            raise ValueError("工坊读取的模板字段与输入不一致")
        stats = report["scene"] = page.evaluate(READBACK)
        print(
            "Workshop",
            stats["count"],
            "pieces,",
            stats["rendered"],
            "/",
            stats["total"],
            "skins,",
            stats["partial"],
            "partial,",
            len(stats["missingModels"]),
            "missing models",
            flush=True,
        )
        if stats["count"] != count or stats["rendered"] != stats["resolved"]:
            raise ValueError("实际渲染件数或皮肤匹配数不符")
        if not args.allow_missing and (stats["missingModels"] or stats["missingSkins"]):
            raise ValueError(
                "缺失模型或皮肤，构件编号从 1 开始 "
                + repr((stats["missingModels"][:20], stats["missingSkins"][:20]))
            )
        canvas = page.locator("#world")
        for spec in views:
            actual = page.evaluate(PHOTO, spec)
            wait_for(lambda: page.evaluate(READY), 60)
            page.wait_for_timeout(300)
            check = page.evaluate(CHECK)
            if (
                errors
                or check["lost"]
                or not check["quality"]
                or check["pending"]
                or (not args.allow_missing and any(check["failures"]))
            ):
                raise RuntimeError((spec["name"], check, errors[:3]))
            # OrbitControls nudges a purely vertical view by a tiny epsilon.
            if (
                actual["rows"] != count
                or abs(actual["aspect"] - w / h) > 1e-5
                or any(math.dist(actual[k], spec[k]) > 0.2 for k in ("eye", "aim"))
            ):
                raise ValueError((spec, actual))
            path = out / (spec["name"] + ".png")
            png = canvas.screenshot(type="png", timeout=45000, scale="css")
            if (
                not png.startswith(b"\x89PNG\r\n\x1a\n")
                or struct.unpack(">II", png[16:24]) != (w, h)
                or not png.endswith(b"IEND\xaeB\x60\x82")
                or len(png) < 3000
            ):
                raise ValueError(f"无效截图 {path}")
            stamp = sha256(png).hexdigest()
            if any(s["sha256"] == stamp for s in report["shots"]):
                raise ValueError(f"相机画面重复 {path}")
            path.write_bytes(png)
            if spec["name"] == "hero":
                cover = canvas.screenshot(
                    type="jpeg", quality=95, scale="css", timeout=45000
                )
                report["coverSha256"] = sha256(cover).hexdigest()
                (out / "WhiteRay.jpg").write_bytes(cover)
            print(path.name, actual["centersInFrame"], "centers in frame", flush=True)
            report["shots"].append(
                dict(**spec, actual=actual, check=check, sha256=stamp, file=path.name)
            )
        if errors:
            raise RuntimeError(errors[:3])
    if args.input.read_bytes() != raw:
        raise ValueError("拍摄时模板内容发生变化，请重新拍摄")
    return report


def gallery(report, out):
    write(out / "review.json", report)
    cards = []
    for s in report["shots"]:
        file, caption = escape(s["file"]), escape(s["caption"])
        cards.append(
            f'<figure><a href="{file}" target="_blank"><img src="{file}" alt="{caption}"></a>'
            f"<figcaption>{caption}　<small>{escape(s['name'])}</small></figcaption></figure>"
        )
    stats = report["scene"]
    body = f"""<!doctype html><html lang="zh-CN"><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(report["title"])}</title>
<style>body{{margin:3vw;background:#0c1c28;color:#faf5e9;font:16px/1.6 system-ui}}
main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(460px,100%),1fr));gap:24px}}
figure{{margin:0}}img{{width:100%;display:block;border-radius:6px}}
small,p{{color:#9fbdc9}}h1{{font-weight:500;letter-spacing:0.1em}}figure:first-child{{grid-column:1/-1}}figcaption{{padding:.5em 0}}</style>
<h1>{escape(report["title"])}</h1><p>方舟建筑工坊　·　{stats["count"]:,} 件　·　
{stats["rendered"]:,} / {stats["total"]:,} 件皮肤已匹配　·　{stats["partial"]:,} 件部分预览　·　
{len(stats["missingModels"]):,} 件缺模型　·　实机施工未验证　·　点击图片查看大图</p>
<main>{"".join(cards)}</main></html>"""
    (out / "index.html").write_text(body, encoding="utf-8")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", type=Path, default=BASE / "manta.json")
    cli.add_argument("--exe", type=Path, default=EXE)
    cli.add_argument("--out", type=Path, default=BASE / "album")
    cli.add_argument("--size", default="1600x900")
    cli.add_argument("--angles", type=Path)
    cli.add_argument("--write-angles", type=Path)
    cli.add_argument("--only", nargs="+")
    cli.add_argument("--light", choices=["studio", "day", "night"], default="studio")
    cli.add_argument("--allow-missing", action="store_true")
    args = cli.parse_args()
    if args.write_angles:
        if args.write_angles.exists():
            cli.error("机位文件已存在，请另选路径")
        write(args.write_angles, DEFAULTS)
        return
    if not re.fullmatch(r"\d{3,4}x\d{3,4}", args.size):
        cli.error("请使用 1600x900 形式的宽高")
    args.size = tuple(map(int, args.size.split("x")))
    views = cameras(
        json.loads(args.angles.read_bytes()) if args.angles else DEFAULTS, args.only
    )
    args.input, args.exe = (
        args.input.resolve(strict=True),
        args.exe.resolve(strict=True),
    )
    report = render(args, views)
    gallery(report, args.out)
    print("Verified", len(views), "frames", args.out / "index.html")


if __name__ == "__main__":
    main()
