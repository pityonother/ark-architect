"""Check the packaged atelier using an empty, temporary WebView2 profile.

python -B tools/test_atelier.py --exe "path/to/ARK Architect.exe"
"""
import argparse
import json
import subprocess
from copy import deepcopy
from pathlib import Path

from group_templates import (
    BASE, DECODE, LIVE, WORK, digest, editor, sync_playwright, tempdir, wait_for,
)

OUT = WORK / "output/mat-pass"
SKIN = {"skin", "skinId", "skinVariant", "skinData"}
EDIT = '#atelier[open][data-mode="edit"][data-ready="true"]'


def windmill():
    rows = json.loads((BASE / "index.json").read_bytes())["items"]
    row = next(r for r in rows if r["title"] == "风车—1")
    stem = row["native"]
    source = BASE / (stem + ".json")
    assert digest(BASE / (stem + ".template")) == stem
    assert digest(source) == row["hash"]
    return json.loads(source.read_bytes())


def download(page, scratch, button, stem, native=False):
    ext = ".template" if native else ".json"
    with page.expect_download(timeout=30000) as event:
        page.locator(button).click()
    item = event.value
    assert item.suggested_filename.lower().endswith(ext), item.suggested_filename
    item.save_as(scratch / (stem + ext))
    if native:
        # Use the existing parser, independently of the browser's export logic.
        subprocess.run(
            ["node", "--input-type=module", "-e", DECODE, str(scratch), stem],
            cwd=WORK, check=True,
        )
    return json.loads((scratch / (stem + ".json")).read_bytes())


def project(page):
    return json.loads(page.evaluate(
        "()=>JSON.parse(localStorage.getItem(arkAssets.storage)).templateText"
    ))


def check_style(before, tide):
    assert len(before["entries"]) == len(tide["entries"]) == 651
    assert before | {"name": tide["name"], "entries": tide["entries"]} == tide
    assert "爱琴海" in tide["name"]
    skins = 0
    for i, (a, b) in enumerate(zip(before["entries"], tide["entries"])):
        assert a | {key: b[key] for key in SKIN | {"colors"}} == b, f"构件 #{i} 信息改变"
        skins += any(a[key] != b[key] for key in SKIN)
    assert skins, "方案没有替换任何皮肤或变体"
    return skins


def paint_roof(page, scratch, tide):
    # Only the 30 primary roof regions in this fixture use the Aegean dye #59.
    # Verify exactly those regions, including the half ramps, and no trim.
    expected = deepcopy(tide)
    targets = [e for e in expected["entries"] if 59 in e["colors"]]
    assert len(targets) == 30, len(targets)
    for e in targets:
        e["colors"] = [1 if n == 59 else n for n in e["colors"]]
    assert page.locator("#atRole").input_value() == "屋瓦"
    assert "30 件" in page.locator("#atTarget").inner_text()
    page.locator('#atDyes button[data-dye="1"]').click()
    page.locator("#atUndo:enabled").wait_for()
    page.locator(EDIT).wait_for()
    assert download(page, scratch, "#atJson", "paint") == expected, "批量染色范围有误"
    page.locator("#atUndo").click()
    page.locator("#atRedo:enabled").wait_for()
    page.locator(EDIT).wait_for()
    assert download(page, scratch, "#atJson", "undo") == tide, "染色撤销不完整"
    page.locator("#atRedo").click()
    page.locator(EDIT).wait_for()
    assert download(page, scratch, "#atJson", "redo") == expected, "染色重做不完整"
    return expected


def pick_piece(page):
    canvas, button = page.locator("#atCanvas"), page.locator("#atLook")
    size = canvas.bounding_box()
    for x, y in [(0.5, 0.5), (0.5, 0.62), (0.45, 0.55), (0.55, 0.43), (0.5, 0.35)]:
        canvas.click(position={"x": size["width"] * x, "y": size["height"] * y})
        if (button.is_visible() and button.is_enabled()
                and page.locator("#atPieceName").inner_text().endswith("VRT 11")):
            break
    else:
        raise AssertionError("未能在画布中选取可换肤的构件")
    name = page.locator("#atPieceName").inner_text()
    assert name.startswith("1 件")
    button.click()
    page.locator("#skinDialog[open] #skinResults button.skinTile").first.wait_for()
    page.locator("#skinExit").click()
    page.locator("#skinDialog").wait_for(state="hidden")
    page.locator(EDIT).wait_for()
    assert page.locator("#atPieceName").inner_text() == name
    return name


def swap_variant(page, scratch, edited):
    page.locator("#atLook").click()
    variant = page.locator("#skinVariant")
    label = variant.locator("option:checked").text_content()
    assert label.startswith("V11 "), label
    page.locator("#skinForward").click()
    label = variant.locator("option:checked").text_content()
    assert label.startswith("V12 "), label
    wait_for(lambda: "cm" in page.locator("#skinSize").inner_text())
    assert "48115" in page.locator("#skinDetails .skinOrigin").inner_text()
    wait_for(lambda: page.locator("#skinResults").evaluate("""s=>{
        const box=s.getBoundingClientRect()
        return [...s.querySelectorAll('img')].every(i=>{
            const r=i.getBoundingClientRect()
            return r.top>=box.bottom||r.bottom<=box.top||(i.complete&&i.naturalWidth>0)
        })
    }"""))
    page.mouse.move(6, 6)
    page.screenshot(path=OUT / "atelier-variant.png", animations="disabled")
    page.locator("#skinApply").click()
    page.locator("#skinDialog").wait_for(state="hidden")
    page.locator(EDIT).wait_for()
    assert page.locator("#atPieceName").inner_text().endswith("VRT 12")
    changed = download(page, scratch, "#atNative", "variant", native=True)
    indices = [i for i, e in enumerate(changed["entries"]) if e != edited["entries"][i]]
    assert len(indices) == 1, indices
    expected = deepcopy(edited)
    e = expected["entries"][indices[0]]
    assert (e["skinId"], e["skinVariant"]) == (1375642, 48115)
    assert e["skinData"]["stringParams"] == ["VRT^11"]
    e["skinData"]["stringParams"] = ["VRT^12"]
    assert changed == expected, "换变体时变体编号以外的数据发生变化"
    page.locator("#atUndo").click()
    page.locator(EDIT).wait_for()
    assert page.locator("#atPieceName").inner_text().endswith("VRT 11")
    return dict(order=indices[0] + 1, series=e["skinVariant"], before=11, after=12)


def check_project(page, scratch, current):
    """A second pass over the applied project must not drift or lose a tint."""
    page.set_viewport_size({"width": 1280, "height": 720})
    page.keyboard.press("j")
    gallery = page.locator('#atelier[open][data-mode="compare"][data-ready="true"]')
    gallery.wait_for(timeout=60000)
    assert page.locator("#atProject").evaluate("b=>b.classList.contains('on')")
    page.locator("#atFace").select_option("iso")
    gallery.wait_for(timeout=60000)
    page.locator("#atLight").select_option("day")
    gallery.wait_for(timeout=60000)
    page.screenshot(path=OUT / "atelier-compact.png", animations="disabled")
    page.locator("#atBase").click()
    page.locator(EDIT).wait_for()
    page.locator('#atelier button[data-scope="dye"]').click()
    page.locator("#atRole").select_option("1")
    assert "30 件" in page.locator("#atTarget").inner_text()
    for code in (106, 47):
        page.locator("#atSearch").fill("#" + str(code))
        page.locator(f'#atDyes button[data-dye="{code}"]').click()
        page.locator(EDIT).wait_for()
        assert "30 件" in page.locator("#atTarget").inner_text()
    page.locator("#atCompare").click()
    page.locator(EDIT).wait_for()
    assert page.locator("#atNative").is_disabled()
    page.locator("#atCompare").click()
    page.locator(EDIT).wait_for()
    out = download(page, scratch, "#atNative", "repeat", native=True)
    wanted = deepcopy(current)
    for e in wanted["entries"]:
        e["colors"] = [47 if n == 1 else n for n in e["colors"]]
    assert wanted | {"name": out["name"]} == out
    page.locator("#atCommit").click()
    page.locator("#atelier").wait_for(state="hidden")
    assert project(page) == out
    page.locator("#undo").click()
    assert project(page) == current
    print("Current project and stable color groups verified", flush=True)


def check_ui(page, scratch, source):
    page.set_viewport_size({"width": 1650, "height": 1050})
    empty = project(page)
    assert not empty["entries"]
    page.locator("#atelierOpen").click()
    page.locator("dialog#atelier[open] #atDemo").click()
    page.locator('#atelier[data-ready="true"]').wait_for(timeout=120000)
    cards = page.locator("#atCards img")
    wait_for(lambda: cards.evaluate_all("""imgs=>imgs.length===4 &&
        imgs.every(i=>i.complete&&i.naturalWidth>0&&i.naturalHeight>0)&&
        new Set(imgs.map(i=>i.src)).size===4"""), 90)
    assert "未就绪" not in page.locator("#atStatus").inner_text()
    page.mouse.move(6, 6)
    page.screenshot(path=OUT / "atelier-gallery.png", animations="disabled")
    print("Four ready previews", flush=True)
    page.locator('#atCards button[data-style="tide"]').click()
    card_changes = int(page.locator("#atCounts b").first.inner_text())
    page.locator("#atEdit").click()
    page.locator(EDIT).wait_for(timeout=60000)
    tide = download(page, scratch, "#atJson", "tide")
    skins = check_style(source, tide)
    assert skins == card_changes, "方案卡片的换肤数量与实际导出不匹配"
    edited = paint_roof(page, scratch, tide)
    print("Verified roof paint, undo and redo", flush=True)
    picked = pick_piece(page)
    page.mouse.move(6, 6)
    page.screenshot(path=OUT / "atelier-edit.png", animations="disabled")
    variant = swap_variant(page, scratch, edited)
    preview = download(page, scratch, "#atNative", "atelier", native=True)
    assert preview == edited, "撤销换肤后工作台导出与之前的染色结果不一致"
    assert project(page) == empty, "应用前工程已被改变"
    page.locator("#atCommit").click()
    page.locator("#atelier").wait_for(state="hidden")
    page.locator('#world[data-pending="0"][data-failures="0"]').wait_for(timeout=60000)
    assert project(page) == edited
    assert page.locator("#count").inner_text().startswith("651 件")
    page.locator("#export").click()
    assert page.locator("#skExport").input_value() == "all"
    assert download(page, scratch, "#getNative", "editor", native=True) == preview
    assert digest(scratch / "atelier.template") == digest(scratch / "editor.template")
    assert download(page, scratch, "#getJSON", "editor-json") == preview
    page.locator("#close").click()
    page.locator("#undo").click()
    assert project(page) == empty, "主工程没有恢复到应用前"
    page.locator("#redo").click()
    assert project(page) == edited, "主工程重做没有恢复修改"
    page.locator('#world[data-pending="0"][data-failures="0"]').wait_for(timeout=60000)
    check_project(page, scratch, preview)
    return {
        "pieces": len(preview["entries"]), "skinChanges": skins, "picked": picked, "variant": variant,
        "repainted": sum(a != b for a, b in zip(tide["entries"], edited["entries"])),
        "hashes": {n: digest(scratch / n) for n in (
            "variant.template", "atelier.template", "editor.template", "editor-json.json",
        )},
    }


def run(exe):
    source = windmill()
    OUT.mkdir(exist_ok=True, parents=True)
    with (
        tempdir() as folder,
        sync_playwright() as pw,
        editor(pw, Path(folder) / "profile", "--empty", exe=exe) as (_, page, issues),
    ):
        try:
            result = check_ui(page, Path(folder), source)
            assert not issues, issues[:5]
            assert windmill() == source, "原件已改变"
        except Exception:
            if not page.is_closed():
                print("Browser errors", issues[:5], flush=True)
                page.screenshot(path=OUT / "atelier-failure.png", timeout=6000)
            raise
    report = json.dumps(result, indent=2, ensure_ascii=False)
    (OUT / "atelier-ui.json").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=LIVE)
    run(parser.parse_args().exe.resolve(strict=True))
