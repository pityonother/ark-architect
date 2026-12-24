"""Import a private collection of original ASA templates. No network or game access.

python -B tools/group_templates.py Downloads.zip
python -B tools/group_templates.py --refresh-covers --exe "path/to/updated/ARK Architect.exe"
python -B tools/group_templates.py --restore-skins --exe "path/to/updated/ARK Architect.exe"
python -B tools/desktop_build.py --reuse-host --install
python -B tools/group_templates.py --verify
python -B tools/group_templates.py --verify-restored

The original ZIP remains unchanged. Only the selected collection is processed.
"""

import argparse
import gzip
import hashlib
import json
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
from collections import Counter
from contextlib import closing
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

from local_data import ROOT, WORK, STORE, digest
from verify_desktop import library_of, verify as verify_pack

BASE = STORE / "collections" / "changqing"
RESTORED = BASE.with_name("changqing-restored")
LIVE = ROOT / "outputs/ARK-Architect-V2/ARK Architect.exe"
DETAIL = ROOT / "outputs/方舟工坊实测/长情群分享"
sys.path.insert(0, str(WORK / "desktop"))
from host_test import editor, tempdir, sync_playwright, wait_for  # noqa: E402


DECODE = """
import {parseBinary} from './exchange/native.js'
import {parseTemplate,stringifyTemplate} from './exchange/exchange.js'
import {readFileSync,writeFileSync} from 'node:fs'
import {deepStrictEqual} from 'node:assert'
import {join} from 'node:path'
const folder = process.argv[1]
for(const hash of process.argv.slice(2)){
 const t = parseBinary(readFileSync(join(folder,hash+'.template')))
 const data = stringifyTemplate(t)
 deepStrictEqual(parseTemplate(data), JSON.parse(JSON.stringify(t)))
 if(!t.entries.length)throw Error('Empty template '+hash)
 writeFileSync(join(folder,hash+'.json'),data,{flag:'wx'})
}
"""


def collect(source, dest):
    files = {}
    with ZipFile(source) as z:
        rows = z.infolist()
        if len(rows) > 1000 or sum(r.file_size for r in rows) > 256 * 1024**2:
            raise ValueError("压缩包超过本地样例导入范围")
        for item in rows:
            # Never use a user provided member name on the filesystem.
            name = item.filename
            if not item.flag_bits & 0x800 and not name.isascii():
                try:
                    name = name.encode("cp437").decode("gb18030")
                except UnicodeError:
                    pass  # zipfile may already have used a Unicode Path extra field
            path = PurePosixPath(name)
            if item.is_dir():
                continue
            if (
                item.flag_bits & 1
                or item.file_size > 8 * 1024**2
                or stat.S_ISLNK(item.external_attr >> 16)
                or path.is_absolute()
                or ".." in path.parts
                or re.search(r"[\\:\x00-\x1f]", name)
                or path.suffix.lower() != ".template"
            ):
                raise ValueError(f"无法导入压缩包成员 {name!r}")
            payload = z.read(item)
            key = hashlib.sha256(payload).hexdigest()
            if key not in files:
                (dest / (key + ".template")).write_bytes(payload)
            files.setdefault(key, []).append(name)
    if not files:
        raise ValueError("没有原版 .template")
    for i in range(0, len(files), 100):
        subprocess.run(
            [
                "node",
                "--input-type=module",
                "-e",
                DECODE,
                str(dest),
                *list(files)[i : i + 100],
            ],
            cwd=WORK,
            check=True,
        )
    items = []
    for key, names in files.items():
        path = dest / (key + ".json")
        t = json.loads(path.read_bytes())
        items.append(
            dict(
                native=key,
                hash=digest(path),
                aliases=sorted(names, key=len),
                creator=t["creator"],
                title=t["name"],
                n=len(t["entries"]),
            )
        )
    return dict(archive=digest(source), items=items)


def summary(dest, manifest):
    stats, result = Counter(), []
    for item in manifest["items"]:
        t = json.loads((dest / (item["native"] + ".json")).read_bytes())
        counts, variants, groups = Counter(), Counter(), Counter()
        for e in t["entries"]:
            skin = e["skin"]
            if skin != "None" and e["skinId"]:
                kind = "proxy" if skin.startswith("/Game/") else "mod"
            elif skin.startswith("/Game/Packs/"):
                kind = "pack"
            elif skin != "None":
                kind = "other"
            elif e["skinVariant"] or e["skinId"] or any(e["skinData"].values()):
                kind = "residual"
            else:
                kind = "base"
            counts[kind] += 1
            if kind != "base":
                groups[(skin, e["skinId"], e["skinVariant"])] += 1
            for v in e["skinData"]["stringParams"]:
                if v.startswith("VRT^"):
                    variants[v] += 1
        counts["box"] = sum(
            "StructureBP_DecorBox_" in e["structure"] for e in t["entries"]
        )
        counts["vrt"] = sum(variants.values())
        counts["all"] = len(t["entries"])
        stats.update(counts)
        result.append(
            {
                **item,
                "counts": dict(counts),
                "vrt": dict(variants),
                "classes": [
                    dict(skin=s, mod=m, series=v, count=n)
                    for (s, m, v), n in groups.most_common()
                ],
            }
        )
    print("Totals", dict(stats), flush=True)
    return dict(archive=manifest["archive"], totals=dict(stats), items=result)


def output(path, data):
    raw = json.dumps(data, ensure_ascii=False, indent=2).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError(f"保留原有文件 {path}")
    else:
        path.write_bytes(raw)


def assert_open(page, dest, item, issues):
    wait_for(
        lambda: page.evaluate(
            """([n,name])=>document.querySelector('#world').dataset.pending==='0' &&
             document.querySelector('#count').textContent.startsWith(n+' 件') &&
             document.querySelector('#project').textContent===name""",
            [item["n"], item["title"]],
        ),
        60,
    )
    page.wait_for_timeout(360)
    if issues or page.locator("#world").get_attribute("data-failures") != "0":
        raise ValueError((item["title"], issues[:2]))
    data = page.evaluate(
        """()=>JSON.parse(localStorage.getItem('ark-architect:local:1')).templateText"""
    )
    if json.loads(data) != json.loads((dest / (item["native"] + ".json")).read_bytes()):
        raise ValueError("打开后内容发生变化 " + item["title"])


def render(dest, manifest, exe, covers=None):
    """Render native originals with the installed WPF editor, never the user's workspace."""
    with (
        tempdir() as root,
        sync_playwright() as pw,
        editor(pw, root, "--empty", exe=exe) as (_, page, issues),
    ):
        page.set_viewport_size({"width": 1440, "height": 930})
        page.locator("#grid").click()
        page.add_style_tag(
            content="""body #stage{position:fixed!important;top:48px;left:270px;
             width:720px!important;height:432px!important;z-index:10}
             body #stage>*:not(canvas){visibility:hidden!important}
             #world{width:100%!important;height:100%!important}"""
        )
        for item in manifest["items"]:
            key = item["native"]
            print("Render", item["title"], flush=True)
            page.locator("#open").click()
            page.locator("#skImport").check()
            page.locator("#file").set_input_files(dest / (key + ".template"))
            page.locator("#dialog").wait_for(state="hidden", timeout=45000)
            page.mouse.move(1260, 800)
            assert_open(page, dest, item, issues)
            target = (covers or dest) / (key + ".jpg")
            page.locator("#world").screenshot(
                path=target, type="jpeg", quality=90, timeout=14000
            )
            if (
                not target.read_bytes().startswith(b"\xff\xd8")
                or target.stat().st_size < 3000
            ):
                raise ValueError("预览截图校验失败")
            item["image"] = digest(target)


def refresh_covers(exe, base=BASE):
    """Publish a complete set of previews without editing the author's files."""
    index = base / "index.json"
    original = digest(index)
    manifest = json.loads(index.read_bytes())
    for row in manifest["items"]:
        key = row["native"]
        if not re.fullmatch("[0-9a-f]{64}", key) or digest(base / (key + ".template")) != key:
            raise ValueError("模板原件校验失败")
        if digest(base / (key + ".json")) != row["hash"]:
            raise ValueError("模板解码记录校验失败")
    store = base / "covers"
    store.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=store) as tmp:
        temp = Path(tmp)
        render(base, manifest, exe, temp)
        keys = {}
        for row in manifest["items"]:
            h = row["image"]
            target = store / (h + ".jpg")
            if not target.exists():
                shutil.copyfile(temp / (row["native"] + ".jpg"), target)
            if digest(target) != h:
                raise ValueError("预览图校验失败")
            keys[row["native"]] = h
        if digest(index) != original:
            raise RuntimeError("模板库已经更新，请重新生成")
        output(temp / "index.json", dict(source=original, images=keys))
        (temp / "index.json").replace(store / "index.json")
    print("Verified previews", len(keys))


def write_guide(lib, items):
    """Only publish coverage information from the actual tested library."""
    db = (lib / "catalog.db").as_uri() + "?mode=ro"
    with (
        closing(sqlite3.connect(db, uri=True)) as conn,
        (lib / "resources.pack").open("rb") as data,
    ):
        start, length = conn.execute(
            "SELECT o.offset,o.size FROM assets a JOIN objects o ON a.sha=o.sha WHERE a.id='wk-index'"
        ).fetchone()
        data.seek(start)
        wk = json.loads(gzip.decompress(data.read(length)))
    files = {
        f["native"]: f
        for w in wk["items"]
        if w.get("collection") == "changqing"
        for f in w["files"]
    }
    originals = sum(len(i["aliases"]) for i in items)
    assert set(files) == {i["native"] for i in items}
    count = sum(i["n"] for i in items)
    matches = sum(f["matched"] for f in files.values())
    skins = sum(f["skins"] for f in files.values())
    lines = [
        "# 长情群分享 · 本机示例库",
        "",
        "在工坊打开「示例库」，点击左侧「长情群分享」。搜索「装饰箱」可以找到带装饰箱的作品。搜索模组编号或内置包名可以定位同一系列的用法。",
        "",
        f"{originals} 份原件合并重复内容后共 {len(items)} 份，合计 {count:,} 件。模板名与署名取自文件本身。保留原始搭配的情况下，逐份打开后的记录和原件解码内容全部一致。逐份保存的原件也都通过了字节校验。",
        "",
        f"当前工坊能匹配 {matches:,} / {skins:,} 件皮肤，其余 {skins - matches:,} 件显示基础建筑并保留原始字段。匹配数仅用于判断本机预览覆盖情况，不代表游戏自动建造成功。",
        "",
        "| 模板名 | 署名 | 构件 | 内置外观 | 外部皮肤 | 预览匹配 | 装饰箱 | 包名或 Mod 编号 |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]

    def safe(s):
        return re.sub(r"[|<>\r\n]", " ", s).strip() or "未署名"

    for item in sorted(items, key=lambda i: -i["n"]):
        f = files[item["native"]]
        provider = "、".join(f["pack"] + f["providers"]) or "—"
        lines.append(
            f"| {safe(item['title'])} | {safe(item['creator'])} | {f['n']:,} | {f['official']:,} | {f['external']:,} | {f['matched']:,} | {f['boxes']} | {provider} |"
        )
    lines += [
        "",
        f"已验证的资源库版本为 `{lib.name}`。重复文件名、各模组的系列编号和 VRT 参数请见 [模板皮肤清单](模板皮肤清单.json)。",
        "",
        "![示例库界面](长情群分享-示例库.png)",
        "",
    ]
    (DETAIL / "示例库核对.md").write_text("\n".join(lines), encoding="utf-8")


def verify_restored(exe):
    """Exercise the two copies, their source links and native downloads in isolation."""
    index = RESTORED / "index.json"
    copies = json.loads(index.read_bytes())
    assert copies["source"] == digest(BASE / "index.json")
    assert {i["from"]["base"] for i in copies["items"]} == {"++1", "哨塔"}
    covers = RESTORED / "covers" / "index.json"
    photos = json.loads(covers.read_bytes()) if covers.exists() else {}
    has_covers = photos.get("source") == digest(index)
    with (
        tempdir() as root,
        sync_playwright() as pw,
        editor(pw, root, "--empty", exe=exe) as (_, page, issues),
    ):
        page.set_viewport_size({"width": 1650, "height": 1130})
        for row in copies["items"]:
            h, source = row["native"], row["from"]
            print("Verify restored", row["title"], flush=True)
            page.locator("#samples").click()
            page.locator('#wkFolders [data-kind="restored"]').click()
            assert page.locator('#wkGrid [data-choose^="rs-"]').count() == 2
            card = page.locator(f'#wkGrid [data-choose="rs-{h[:10]}"]')
            card.click()
            if has_covers:
                wait_for(lambda: card.locator("img").evaluate("e=>e.complete&&e.naturalWidth>0"))
                photo = page.evaluate("""async h=>{
                    const bytes=await arkAssets.binary('group-photo-'+h)
                    const hash=await crypto.subtle.digest('SHA-256',bytes)
                    return [...new Uint8Array(hash)].map(n=>n.toString(16).padStart(2,'0')).join('')
                }""", h)
                assert photo == photos["images"][h]
            assert source["note"] in page.locator("#wkInspect").inner_text()
            original = "cq-" + source["original"][:10]
            donor = "cq-" + source["source"][:10]
            assert page.locator(f'#wkInspect [data-related="{donor}"]').count() == 1
            page.locator(f'#wkInspect [data-related="{original}"]').click()
            assert "保存原件" in page.locator("#wkRaw").inner_text()
            assert page.locator("#wkSearch").input_value() == "#" + original
            page.locator(f'#wkInspect [data-related="rs-{h[:10]}"]').click()
            assert "保存副本" in page.locator("#wkRaw").inner_text()
            assert page.locator("#wkSkins").is_checked()
            with page.expect_download() as dl:
                page.locator("#wkRaw").click()
            downloaded = Path(root) / (h + ".template")
            dl.value.save_as(downloaded)
            assert digest(downloaded) == h == digest(RESTORED / (h + ".template"))
            page.locator("#wkOpen").click()
            page.locator("#wk").wait_for(state="hidden", timeout=45000)
            assert_open(page, RESTORED, row, issues)
            matches = page.evaluate("""()=>arkAssets.testView.rows.filter(r=>r?.p?.startsWith('@skin/')).length""")
            assert matches == {"++1": 30, "哨塔": 133}[source["base"]], matches
            print("Verified", row["n"], "pieces", matches, "skins", h)
        assert not issues, issues[:3]


def verify(exe):
    """Open every card and compare both editor state and downloadable originals."""
    items = json.loads((BASE / "index.json").read_bytes())["items"]
    lib = library_of(exe.parent)
    stats = verify_pack(lib)
    covers = BASE / "covers" / "index.json"
    overlay = json.loads(covers.read_bytes()) if covers.exists() else {}
    photos = overlay.get("images", {}) if overlay.get("source") == digest(BASE / "index.json") else {}
    print("Resources", lib.name, stats["works"], stats["parts"])
    with (
        tempdir() as root,
        sync_playwright() as pw,
        editor(pw, root, "--empty", exe=exe) as (_, page, issues),
    ):
        page.set_viewport_size({"width": 1650, "height": 1130})
        page.locator("#samples").click()
        page.locator("#wkSearch").fill("#212")
        page.locator("#wkOpen").wait_for()
        page.locator('#wkFolders [data-kind="changqing"]').click()
        assert page.locator("#wkGrid [data-choose]").count() == len(items)
        assert not page.locator("#wkSearch").input_value()
        page.wait_for_timeout(600)
        DETAIL.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=DETAIL / "长情群分享-示例库.png")
        for i, item in enumerate(items):
            print("Verify", i + 1, item["title"], flush=True)
            if i:
                page.locator("#samples").click()
            ident = "cq-" + item["native"][:10]
            card = page.locator(f'#wkGrid [data-choose="{ident}"]')
            card.click()
            wait_for(
                lambda: card.locator("img").evaluate("e=>e.complete&&e.naturalWidth>0")
            )
            assert page.locator("#wkSkins").is_checked()
            with page.expect_download() as download:
                page.locator("#wkRaw").click()
            out = Path(root) / (item["native"] + ".template")
            download.value.save_as(out)
            assert digest(out) == item["native"]
            page.locator("#wkOpen").click()
            page.locator("#wk").wait_for(state="hidden", timeout=45000)
            assert_open(page, BASE, item, issues)
            if photos:
                actual = page.evaluate("""async id=>{
                 const bytes=await arkAssets.binary('group-photo-'+id)
                 const hash=await crypto.subtle.digest('SHA-256',bytes)
                 return [...new Uint8Array(hash)].map(n=>n.toString(16).padStart(2,'0')).join('')
                }""",item["native"])
                assert actual == photos[item["native"]]
            with_skins = page.evaluate("""()=>arkAssets.testView.rows.filter(r=>r?.p?.startsWith('@skin/')).length""")
            if page.locator("#skinLocations").count():
                page.locator("#skinLocations summary").click()
                first = page.locator("#skinLocations [data-skin-at]").first
                position = first.get_attribute("data-skin-at")
                first.click()
                wait_for(lambda: "构件 #" + position in page.locator("#info").inner_text())
                if with_skins:
                    page.locator("#skShow").click()
                    wait_for(lambda: page.evaluate("""()=>arkAssets.testView.rows.every(r=>!r?.p?.startsWith('@skin/'))"""))
                    page.locator("#skShow").click()
                    wait_for(lambda: page.evaluate("""()=>arkAssets.testView.rows.filter(r=>r?.p?.startsWith('@skin/')).length""")==with_skins)
                assert_open(page, BASE, item, issues)
        page.locator("#samples").click()
        page.locator("#wkReset").click()
        page.locator("#wkSearch").fill("长情")
        assert page.locator('#wkGrid [data-choose^="cq-"]').count() == len(items)
        page.locator("#wkSearch").fill("#212")
        assert page.locator("#wkSkins").is_checked() is False
        assert not issues, issues[:3]
    write_guide(lib, items)
    print("Verified", len(items), "templates", sum(i["n"] for i in items), "pieces")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path, nargs="?")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--verify-restored", action="store_true",
                      help="只校验两份皮肤补全副本的下载、原件跳转和打开结果")
    mode.add_argument("--refresh-covers", action="store_true")
    mode.add_argument("--restore-skins", action="store_true",
                      help="按同源部件补全灯笼与哨塔，另存副本并生成两个封面")
    p.add_argument("--exe", type=Path, default=LIVE)
    args = p.parse_args()
    if args.refresh_covers or args.restore_skins:
        # Other private collections may not contain these four source templates.
        titles = {i["title"] for i in json.loads((BASE / "index.json").read_bytes())["items"]}
        restore = args.restore_skins or {"++1", "+1", "00099", "哨塔"} <= titles
        if restore and (args.restore_skins or not (RESTORED / "index.json").exists()):
            subprocess.run(["node", str(ROOT / "tools/restore_group_skins.mjs")],
                           cwd=ROOT, check=True)
        if args.refresh_covers:
            refresh_covers(args.exe.resolve())
        if restore:
            refresh_covers(args.exe.resolve(), RESTORED)
        return
    if args.verify_restored:
        verify_restored(args.exe.resolve())
        return
    if args.verify:
        verify(args.exe.resolve())
        return
    if not args.source:
        p.error("需要压缩包路径")
    if BASE.exists():
        m = json.loads((BASE / "index.json").read_bytes())
        if m["archive"] != digest(args.source):
            raise FileExistsError("本机已有其他版本，未替换")
        print("已在本机资源目录登记", BASE)
        return
    BASE.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=BASE.parent) as folder:
        dest = Path(folder)
        manifest = collect(args.source, dest)
        info = summary(dest, manifest)
        output(DETAIL / "模板皮肤清单.json", info)
        render(dest, manifest, args.exe.resolve())
        output(dest / "index.json", manifest)
        dest.rename(BASE)
        print("Prepared", BASE)


if __name__ == "__main__":
    main()
