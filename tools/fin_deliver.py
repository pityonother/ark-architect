"""Verify the three cantilever experiments, then assemble a local-only gallery."""

import argparse
import json
import math
from pathlib import Path
import shutil

from fin_publish import OUT, FIN, read
from ray_luna_delivery import sha, archive

HERE = Path(__file__).resolve().parent
DESC = {
    "join": ("合建", 417, 685, 52, 30, "借用霁月主厅的三块顶板，翼下零新增落地支撑。"),
    "arc": ("单墩", 61, 329, 52, 30, "一座地基、五节柱子与三块顶板，托起整片左翼。"),
    "sail": ("三墩", 93, 93, 54, 54, "长帘与桥毯铺在真实翼脊上，观察分段转折。"),
}
NOTES = {
    "join-hero": "霁月主厅 365 件，新增 52 个装饰箱。翼下没有新增落地支撑。",
    "join-front": "从翼根舒展到上挑的翼尖。斜杆随皮肤显示，不承重。",
    "join-top": "同色同模型分组，复现初稿 320 个可见模型。",
    "join-belly": "从下方看，翼下没有落地柱。装饰箱都放在主厅顶板上。",
    "join-root": "挂箱集中在三块顶板上。这里只测试了合建，没有给旧主厅追加施工。",
    "join-crown": "工坊稿展开成 685 件，可独立调整每块翼板。",
    "join-fold": "翼面用于观赏，120 个取样点都没有测到可行走表面。",
    "arc-front": "独立翼座只落一个墩，去掉主厅后方便观察悬挑。",
    "arc-top": "52 个装饰箱挂载 320 个模型，其中 30 箱带 BSE 缩放。",
    "sail-front": "普通变体组合成的翼面折角较明显，保留作对照。",
}


def put(path, obj):
    path.write_text(
        json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf8"
    )


def check_hall(now):
    """Compare runtime appearances independent of per-PIE VRT numbering."""
    old = read(OUT / "manta-pie/rayLuna1/fit2/native/audit.json")

    def extract(audit):
        assert audit["meta"]["yaw"] == 0
        origin = audit["meta"]["origin"]
        actors = {}
        for row in audit["entries"]:
            i = row["index"]
            if i >= 365:
                continue
            obj = row["actual"]
            meshes = []
            for comp in obj["visible"]:
                pos, rot, scale = comp["world"]
                slots = [
                    m.rsplit(".", 1)[-1].rsplit("_", 1)[0] for m in comp["materials"]
                ]
                meshes.append(
                    (
                        comp["asset"],
                        slots,
                        rot,
                        scale,
                        [p - o for p, o in zip(pos, origin, strict=True)],
                    )
                )
            assert meshes and not obj["hidden"]
            actors[i] = (
                obj["cl"],
                obj["colors"],
                [s for s in obj["skinStrings"] if not s.startswith("VRT^")],
                meshes,
                obj["skinStrings"],
            )
        return actors

    before, after = extract(old), extract(now)
    shifts = []
    changed = 0
    for i in range(365):
        a, b = before[i], after[i]
        assert a[:3] == b[:3]
        changed += a[4] != b[4]
        for x, y in zip(a[3], b[3], strict=True):
            assert x[:4] == y[:4]
            shifts.append(math.dist(x[4], y[4]))
    assert max(shifts) < 0.05
    return dict(
        unchangedHallPieces=365, hallVrtReindexed=changed, hallMaxShiftCm=max(shifts)
    )


def verify(k, trial):
    _, count, expanded, boxes, scales, _ = DESC[k]
    recipe = OUT / ("ray-fin-" + k)
    preview = FIN / ("preview-" + k)
    project = preview / f"WhiteRay-Fin-{k}.arkwork"
    review = read(preview / "review.json")
    assert sha(project) == read(preview / "alignment.json")["projectSha256"]
    assert (
        review["edit"]["undoMatchesSource"]
        and review["scene"]["count"] == review["scene"]["rendered"] == expanded
    )
    assert not review["scene"]["partial"] and not review["scene"]["missingModels"]
    snap = read(trial / "scene.json")
    assert (
        snap["state"] == "complete"
        and snap["defaultCollision"]
        and not snap["diagnostic"]
        and not snap["moves"]
    )
    (a,) = snap["stages"]
    assert (
        a["nativeRoundtrip"]
        and a["autoObserved"]
        and a["method"] == "menu"
        and a["weapon"] == "WeapBaseClipboardAndHammer_C"
    )
    assert (
        a["fireCount"] == a["acceptClicks"] == a["templateClicks"] == 1
        and a["accepted"]
        and a["selected"]
    )
    assert not (
        a["invalidSkins"]
        or a["issues"]
        or a["moves"]
        or a["changedOnUpload"]
        or a["displacement"]
    )
    assert {i for row in a["skinChecks"] for i in row["ids"]} == set(range(count))
    assert all(row["series"] == [7301] for row in a["skinChecks"])
    assert (
        a["nativeCount"]
        == a["comparison"]["matched"]
        == a["remainingAfterComplete"]
        == count
    )
    assert (
        not a["comparison"]["cosmeticDifferences"]
        and not a["comparison"]["skinVariantDifferences"]
    )
    data = read(trial / "job.json")["parts"][0]["template"]
    assert data == read(recipe / "unified.json") and read(
        recipe / "source.json"
    ) == read(trial / "source.json")
    expected = data["entries"]
    audit = read(trial / "native/audit.json")
    seen = {v["index"]: v["actual"] for v in audit["entries"]}
    assert len(expected) == len(seen) == audit["meta"]["visible"] == count
    for i, e in enumerate(expected):
        r = seen[i]
        assert (
            r["cl"] == e["structure"]
            and r["skin"] == e["skin"]
            and r["skinStrings"] == e["skinData"]["stringParams"]
        )
        assert r["cosmeticVariant"] == e["skinVariant"] == 7301 and r["visible"]
    hosts = [
        i
        for i, v in seen.items()
        if "DecorBox" in v["cl"] and (k != "join" or i >= 365)
    ]
    assert (
        len(hosts) == boxes
        and sum(
            any(s.startswith("BSE^") for s in seen[i]["skinStrings"]) for i in hosts
        )
        == scales
    )
    extra = {}
    if k == "sail":
        assert read(trial / "grades.json")["totals"]["fullPoseOK"] == count
    else:
        if k == "join":
            hub = read(OUT / "manta-pie/rayLuna1/fit2/source.json")[0]["template"][
                "entries"
            ]
            assert len(hub) == 365 and hub == read(recipe / "master.json")["entries"]
        match = read(trial / "fin-compare.json")
        assert (
            match["passed"]
            and match["totals"]["fullOK"] == 320
            and match["trialSha256"] == sha(trial / "native/audit.json")
        )
        assert match["referenceSha256"] == sha(OUT / "manta-pie/ray1/scaled/audit.json")
        assert sorted(
            v["host"] for v in read(recipe / "layout.json")["groups"]
        ) == sorted(hosts)
        names = {seen[i]["name"] for i in hosts}
        components = [
            r for r in read(trial / "player-collision.json")["rows"] if r[1] in names
        ]
        assert len(components) == 320 and all(
            "NO_COLLISION" in r[4] and "IGNORE" in r[5] for r in components
        )
        probe = read(trial / "floor.json")
        assert len(probe["wing"]) == 120 and len(probe["control"]) == 3
        assert all(x["walkable"] for x in probe["control"]) and not any(
            x["block"] or x["walkable"] for x in probe["wing"]
        )
        extra = dict(
            wingMeshes=320, walkableWing=0, wingSamples=120, walkableControls=3
        )
    if k == "join":
        extra.update(check_hall(audit))
    stats = dict(
        trial=trial.name,
        engine=snap["engine"],
        defaultCollision=snap["defaultCollision"],
        weapon=a["weapon"],
        built=count,
        templateClicks=a["templateClicks"],
        accepted=a["acceptClicks"],
        fires=a["fireCount"],
        visible=audit["meta"]["visible"],
        bse=audit["meta"]["withBse"],
        wingBoxes=boxes,
        wingBse=scales,
        workshop=expanded,
        templateSha256=sha(trial / "01.template"),
        projectSha256=sha(project),
        **extra,
    )
    return stats, project, review["shots"]


def make(dest, trials):
    assert not dest.exists() and not dest.with_suffix(".zip").exists()
    data = dict(frames=[])
    stats = {}
    files = {}
    for k, trial in zip(DESC, trials, strict=True):
        label, count, _, boxes, scales, hint = DESC[k]
        facts, project, views = verify(k, trial)
        stats[k] = facts
        files[project.name] = project
        for name in (
            "scene.json",
            "names.json",
            "native/audit.json",
            "native/lighting.json",
            "fin-compare.json",
            "fin-compare.csv",
            "floor.json",
            "player-collision.json",
            "grades.json",
            "grades.csv",
        ):
            if (trial / name).is_file():
                files[f"实测/{k}/{name}"] = trial / name
        files[f"仅DevKit实验/{k}/{k}.template"] = trial / "01.template"
        for name in ("theme", "master", "plan", "unified", "layout", "source", "job"):
            path = OUT / f"ray-fin-{k}" / (name + ".json")
            if path.is_file():
                files[f"仅DevKit实验/{k}/{path.name}"] = path
        files[f"实测/{k}/工坊分件.csv"] = project.parent / "构件分区.csv"
        native = trial / "native"
        status = read(native / "progress.json")
        assert status["status"] == "done" and status["restored"] and not status["error"]
        light = read(native / "lighting.json")
        assert light["gain"] == 0 and light["temporary"]
        for angle, view in zip(light["views"], views, strict=True):
            assert all(
                angle[key] == view[key]
                for key in ("name", "eye", "aim", "fov", "caption")
            )
            name = view["name"]
            key = k + "-" + name
            files["workshop/" + key + ".png"] = project.parent / (name + ".png")
            for src, mode in [("photos", "day"), ("night", "night")]:
                (photo,) = (native / src).glob(name + "0*.png")
                meta = read(photo.with_suffix(".json"))
                assert meta["shown"] == count and all(
                    meta[v] == view[v] for v in ("name", "eye", "aim", "fov")
                )
                files[mode + "/" + key + ".png"] = photo
            data["frames"].append(
                dict(
                    id=key,
                    title=label + " · " + view["caption"],
                    caption=NOTES.get(key, hint),
                    count=count,
                    decor=boxes,
                    bse=scales,
                )
            )
    assert len(data["frames"]) == 26
    html = (HERE / "ray_luna.html").read_text(encoding="utf8")
    html = (
        html.replace("霁月版", "左翼悬挑实验")
        .replace("<h1>逐潮 · 云海白鳐</h1>", "<h1>云海白鳐</h1>")
        .replace("件构件", "件实建")
        .replace("个装饰箱", "个翼面装饰箱")
        .replace("处 BSE 缩放", "处翼面 BSE")
    )
    html = html.replace(
        "夜景使用摄影补光，补光不会写入模板锤文件。",
        "依赖实验主题 · 悬翼仅供观赏，不能行走。",
    )
    html = html.replace("mode='night'", "mode='day'").replace(
        "file('night',f.id)", "file('day',f.id)"
    )
    line = "for(const id of ['count','decor','bse'])$(id).textContent=number.format(gallery[id])"
    html = html.replace(line, "").replace(
        "$('index').textContent=pad(index+1)",
        line.replace("gallery[id]", "f[id]")
        + "\n  $('index').textContent=pad(index+1)",
    )
    html = html.replace("__GALLERY__", json.dumps(data, ensure_ascii=False))
    files["阅读说明.md"] = HERE.parent / "docs/white-ray-fin.md"
    for rel, path in files.items():
        target = dest / rel
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copy2(path, target)
        assert sha(path) == sha(target)
    put(dest / "实测/summary.json", stats)
    (dest / "index.html").write_text(html, encoding="utf8")
    archive(dest, dest.with_suffix(".zip"), dest.rglob("*"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("dest", type=Path)
    cli.add_argument("trials", type=Path, nargs=3, help="join, arc, sail")
    args = cli.parse_args()
    make(args.dest, args.trials)
