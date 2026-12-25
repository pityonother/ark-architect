"""Open White Ray through the installed workshop, in an isolated temporary profile.

python -B tools/manta_smoke.py
python -B tools/manta_smoke.py --exe "path/to/ARK Architect.exe"
"""

import argparse
from hashlib import sha256
import json
import math
from pathlib import Path

from group_templates import (
    LIVE,
    assert_open,
    editor,
    sync_playwright,
    tempdir,
    wait_for,
)
from manta_review import BASE, CHECK, READBACK, READY, DEFAULTS, write


# Observe the initial camera and choose a real pixel on a selectable mesh.
# Do not reframe, move the camera or access the application's selection state.
FRAME = """()=>{
 const v=arkAssets.testView,c=v.cam,b=v.canvas.getBoundingClientRect()
 const xyz=p=>[p.x,p.z,p.y]
 c.updateMatrixWorld()
 const visible=[],p=c.position.clone()
 const locked=new Set(JSON.parse(localStorage.getItem(arkAssets.storage)).locked)
 v.rows.forEach(row=>{
   if(!row)return
   row.box.getCenter(p).project(c)
   if(Math.abs(p.x)>1||Math.abs(p.y)>1||Math.abs(p.z)>1)return
   visible.push([p.x,p.y])
 })
 const result={eye:xyz(c.position),aim:xyz(v.controls.target),verticalFov:c.fov,
   aspect:c.aspect,centersInFrame:visible.length}
 for(const [x,y] of visible.sort(([a,b],[c,d])=>a*a+b*b-c*c-d*d).slice(0,180)){
   const clientX=Math.round(b.left+(1+x)*b.width/2)
   const clientY=Math.round(b.top+(1-y)*b.height/2)
   if(document.elementFromPoint(clientX,clientY)!==v.canvas)continue
   const hit=v.hit({clientX,clientY}).result
   if(hit&&!locked.has(hit.i))return {...result,pick:[hit.i,clientX,clientY]}
 }
 throw Error('未能点到可编辑构件')
}"""


def readback(page):
    body = page.evaluate(
        "()=>JSON.parse(localStorage.getItem(arkAssets.storage)).templateText"
    )
    return json.loads(body)


def smoke(exe):
    folder = BASE / "smoke"
    folder.mkdir(parents=True, exist_ok=True)
    raw = (BASE / "manta.json").read_bytes()
    model = json.loads(raw)
    n = len(model["entries"])
    report = dict(title=model["name"], count=n, inputSha256=sha256(raw).hexdigest())
    with (
        tempdir() as td,
        sync_playwright() as pw,
        editor(pw, td, "--empty", exe=exe) as (_, page, errors),
    ):
        page.set_viewport_size({"width": 1760, "height": 1080})
        page.locator("#labOpen").click()
        page.locator('[data-pane="works"]').click()
        card = page.locator("#labWorks .labOriginal")
        cover = card.locator('.labCover[data-demo="white-ray"]')
        cover.wait_for(state="visible", timeout=45000)
        cover.locator("img").evaluate("img=>img.decode()")
        if (
            card.locator("h3").inner_text() != model["name"]
            or page.evaluate("()=>arkAssets.boot.summary.whiteRay.pieces") != n
        ):
            raise ValueError("白鳐作品卡名称或件数不符")
        page.mouse.move(1, 1)
        page.screenshot(path=folder / "01-card.png")
        cover.click()
        page.locator("#lab").wait_for(state="hidden", timeout=90000)
        page.mouse.move(1, 1)
        item = dict(n=n, title=model["name"], native="manta")
        assert_open(page, BASE, item, errors)
        wait_for(lambda: page.evaluate(READY), 120)
        page.wait_for_timeout(550)
        page.screenshot(path=folder / "02-open.png")
        stats = report["scene"] = page.evaluate(READBACK)
        check = report["render"] = page.evaluate(CHECK)
        camera = report["camera"] = page.evaluate(FRAME)
        if stats["count"] != n or camera["centersInFrame"] != n:
            raise ValueError(("首屏未完整显示", n, stats["count"], camera))
        if (
            not stats["rendered"]
            or stats["rendered"] != stats["total"]
            or stats["resolved"] != stats["total"]
            or stats["missingModels"]
            or stats["missingSkins"]
        ):
            raise ValueError(("皮肤或模型未匹配", stats))
        if (
            errors
            or any(check["failures"])
            or check["lost"]
            or check["pending"]
            or not check["quality"]
        ):
            raise RuntimeError(("渲染检查失败", check, errors[:3]))
        if readback(page) != model:
            raise ValueError("与白鳐源模板不一致")
        stops = [s for s in DEFAULTS if s.get("stop")]
        buttons = page.locator("#roseTour [data-eye]")
        if buttons.all_inner_texts() != [s["stop"] for s in stops]:
            raise ValueError("白鳐镜头菜单与实拍清单不一致")
        visited = []
        for j in [*range(1, len(stops)), 0]:
            buttons.nth(j).click()
            wait_for(lambda: page.evaluate(READY), 30)
            camera_state = page.evaluate("""()=>{const v=arkAssets.testView,
                 xyz=p=>[p.x,p.z,p.y]
                 return {eye:xyz(v.cam.position),aim:xyz(v.controls.target)}
             }""")
            if any(
                math.dist(camera_state[k], stops[j][k]) > 0.2 for k in ("eye", "aim")
            ):
                raise ValueError(("镜头位置不符", stops[j], camera_state))
            visited.append(stops[j]["stop"])
        report["visited"] = visited
        index, x, y = camera.pop("pick")
        page.mouse.click(x, y)
        page.locator("#flip").click()
        changed = readback(page)
        piece = changed["entries"][index]
        piece["bIsFlipped"] = not piece["bIsFlipped"]
        if changed != model:
            raise ValueError("单件翻转未生效或其他构件同步变化")
        page.locator("#undo").click()
        wait_for(lambda: page.evaluate(READY), 60)
        if readback(page) != model or page.evaluate(READBACK) != stats or errors:
            raise ValueError(("撤销后工程或皮肤未能恢复", errors[:3]))
        report["edit"] = dict(part=index + 1, flipped=True, undoMatchesSource=True)
        page.locator("#export").click()
        page.locator("#skExport").select_option("all")
        if json.loads(page.locator("#json").input_value()) != model:
            raise ValueError("界面导出与原始工程不一致")
        with page.expect_download(timeout=30000) as download:
            page.locator("#getNative").click()
        saved = download.value.path().read_bytes()
        if saved != (BASE / "WhiteRay.template").read_bytes():
            raise ValueError("界面导出与原生文件内容不同")
        page.locator("#close").click()
        native = folder / "WhiteRay.template"
        native.write_bytes(saved)
        page.locator("#open").click()
        page.locator("#skImport").check()
        page.locator("#file").set_input_files(native)
        page.locator("#dialog").wait_for(state="hidden", timeout=45000)
        wait_for(lambda: page.evaluate(READY), 60)
        page.locator("#export").click()
        with page.expect_download(timeout=30000) as download:
            page.locator("#getJSON").click()
        exported = download.value.path().read_bytes()
        if json.loads(exported) != model or errors:
            raise ValueError(("原生文件回读有差异", errors[:3]))
        report["export"] = dict(
            templateSha256=sha256(saved).hexdigest(),
            nativeBytes=len(saved),
            exactJson=exported == raw,
            reimportMatchesSource=True,
        )
    write(folder / "verification.json", report)
    print(
        "Verified",
        n,
        "pieces,",
        stats["rendered"],
        "skins, flip/undo",
        index + 1,
        folder,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--exe", default=LIVE, type=Path)
    smoke(cli.parse_args().exe.resolve(strict=True))
