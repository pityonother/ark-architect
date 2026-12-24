"""Capture paired, camera-locked views in two isolated Windows workshop builds."""
import argparse
import json
from pathlib import Path

from group_templates import (BASE, DETAIL, LIVE, assert_open, editor, sync_playwright,
                             tempdir, wait_for)
from verify_desktop import library_of


def capture(exe, folder, items, views, new):
    with tempdir() as root, sync_playwright() as pw, editor(
        pw, root, "--empty", exe=exe
    ) as (_, page, issues):
        page.set_viewport_size({"width": 1640, "height": 1050})
        page.locator("#grid").click()
        page.add_style_tag(content="""
            body #stage{position:fixed!important;top:60px;left:260px;
              width:1060px!important;height:740px!important;z-index:10}
            body #stage>*:not(canvas){visibility:hidden!important}
            #world{width:100%!important;height:100%!important}
        """)
        for key, item in items.items():
            page.locator("#open").click()
            page.locator("#skImport").check()
            page.locator("#file").set_input_files(BASE / (key + ".template"))
            page.locator("#dialog").wait_for(state="hidden", timeout=45000)
            page.mouse.move(10, 50)
            assert_open(page, BASE, item, issues)
            view = page.evaluate("""([current, previous])=>{
              const v=arkAssets.testView
              const leaf=v.rows.findLast(r=>r?.e.skinId===1247925)
              const lamp=v.rows.find(r=>r?.e.skinId===1338202)
              if(current){
                v.frameView('iso',leaf?new Set([leaf.i]):null,
                    leaf?[1,.22,.82]:lamp?[.58,.52,1.1]:[.8,.58,1.16],leaf?3.25:1.1)
                // Stand on the walkway inside the canopy. A full-template
                // framing hides the emitter behind the outer trees.
                if(leaf && v.rows.some(r=>r?.e.skinId===1308587)){
                  const {x,y,z}=leaf.e.loc
                  v.cam.position.set(x-380,z+301,y+624)
                  v.controls.target.set(x,z+146,y)
                  v.cam.lookAt(v.controls.target)
                  v.controls.update()
                }
              }else{
                v.frameView('iso')
                v.cam.position.fromArray(previous.eye)
                v.controls.target.fromArray(previous.target)
                v.cam.lookAt(v.controls.target)
                v.controls.update()
              }
              v.draw(true)
              return {eye:v.cam.position.toArray(),target:v.controls.target.toArray(),
                n:v.rows.filter(r=>r?.p?.startsWith('@skin/')).length,
                detail:!!leaf, lights:v.appearances.fx?.group.children.length||0}
            }""", [new, views.get(key)])
            if new:
                views[key] = view
            else:
                for k in ("eye", "target"):
                    assert max(abs(x-y) for x, y in zip(view[k],views[key][k])) < .001
                views[key]["before"] = view["n"]
            page.wait_for_timeout(500)
            if issues:
                raise ValueError(issues[:3])
            name = key[:10] + ("-new.jpg" if new else "-old.jpg")
            page.locator("#world").screenshot(path=folder / name, type="jpeg", quality=94)
            print(item["title"], name, view["n"], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--exe", type=Path, default=LIVE)
    parser.add_argument("--audit", type=Path, required=True)
    args = parser.parse_args()
    report = json.loads(args.audit.read_bytes())
    assert library_of(args.exe.parent).name == report["signature"]["library"][:24]
    changed = {r["native"]:r for r in report["samples"] if r.get("restored")}
    assert changed, "Provide an audit with a pre-update baseline"
    items = {i["native"]:i for i in json.loads((BASE/"index.json").read_bytes())["items"]
             if i["native"] in changed}
    out = DETAIL / "外观对照" / "同视角"
    out.mkdir(exist_ok=True, parents=True)
    views = {}
    capture(args.exe.resolve(), out, items, views, True)
    capture(args.before.resolve(), out, items, views, False)
    rows = []
    for key, info in changed.items():
        view = views[key]
        assert (view["n"], view["before"]) == (info["matched"], info["previous"])
        rows.append(dict(info, detail=view["detail"]))
    rows.sort(key=lambda r:(r["matched"]!=r["active"],-r["restored"]))
    data = json.dumps(dict(rows=rows, totals=report["active"]),ensure_ascii=False)
    html = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    target = DETAIL / "工坊外观对照.html"
    target.write_text(html.replace("/*REPORT*/null",data.replace("<",r"\u003c")), encoding="utf-8")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge",headless=True)
        page = browser.new_page(viewport={"width":1440,"height":900})
        page.goto(target.as_uri())
        for i in reversed(range(len(rows))):
            page.locator("#items button").nth(i).click()
            wait_for(lambda:page.evaluate("()=>[...document.images].every(im=>im.complete&&im.naturalWidth>0)"))
        page.screenshot(path=out/"对照页.png")
        browser.close()


if __name__ == "__main__":
    main()
