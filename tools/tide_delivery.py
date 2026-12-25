"""Package only actual tested binaries, the editable visual project and the matching gallery."""

import argparse
import json
from pathlib import Path
from shutil import copy2
from ray_luna_delivery import archive
from tide_audit import audit, read, digest
from tide_publish import D, NAME
from math import dist

HERE = Path(__file__).resolve().parent


def deliver(trial, dest):
    if dest.exists() or dest.with_suffix(".zip").exists():
        raise FileExistsError("已有交付版本，请使用新的目录名")
    report = audit(trial)
    files = {}

    def include(path, target):
        assert path.is_file() and target not in files
        files[target] = path

    preview = D / ("preview-" + trial.name)
    review = read(preview / "review.json")
    info = read(preview / "alignment.json")
    count = report["count"]
    stability = read(trial / "stability.json")
    assert (
        stability["expected"] == stability["live"] == count and stability["afterPhotos"]
    )
    assert not stability["missing"] and not stability["unexpected"]
    assert review["edit"]["undoMatchesSource"]
    assert review["scene"]["rendered"] == review["scene"]["count"] == info["count"]
    assert not review["scene"]["partial"] and not review["scene"]["missingModels"]
    assert info["projectSha256"] == digest(preview / (NAME + ".arkwork"))
    assert review["inputSha256"] == digest(preview / (NAME + ".json"))
    assert info["sourceSha256"] == digest(D / (trial.name + "-visual.json"))
    assert read(trial / "native/audit.json") == read(trial / "moon/audit.json")
    lights = {}
    for name in ("native", "moon"):
        status = read(trial / name / "progress.json")
        assert status["status"] == "done" and status["restored"] and not status["error"]
        light = read(trial / name / "lighting.json")
        assert light["temporary"] and light["geometry"] == "completed hammer trial"
        if name == "moon":
            assert not light["gain"] and not light["lamps"]
        lights[name] = {s["name"]: s for s in light["views"]}
        include(trial / name / "lighting.json", f"实测/{name}-lighting.json")
    data = {key: report[key] for key in ("count", "decor", "bse")}
    data["frames"] = []
    angles = read(D / "angles.json")
    assert len(angles) == len(lights["native"]) == 39 and len(lights["moon"]) == 8

    def validate(ang, test):
        assert ang["name"] == test["name"] and ang["fov"] == test["fov"]
        assert all(dist(ang[k], test[k]) < 0.001 for k in ("eye", "aim"))

    for s, v in zip(angles, review["shots"], strict=True):
        k = s["name"]
        validate(s, v)
        assert (
            dist(s["eye"], v["actual"]["eye"]) < 0.001
            and dist(s["aim"], v["actual"]["aim"]) < 0.001
        )
        assert v["sha256"] == digest(preview / v["file"])
        include(preview / v["file"], "workshop/" + k + ".png")
        for run, src, group in [
            ("native", "photos", "day"),
            ("native", "night", "night"),
            ("moon", "night", "moon"),
        ]:
            if run == "moon" and k not in lights[run]:
                continue
            validate(s, lights[run][k])
            (path,) = (trial / run / src).glob(k + "0*.png")
            meta = read(path.with_suffix(".json"))
            validate(s, meta)
            assert meta["shown"] == count and meta["n"] == count
            include(path, group + "/" + k + ".png")
        data["frames"].append(
            dict(
                id=k,
                title=s["caption"],
                caption=s["note"],
                group=s["group"],
                moon=k in lights["moon"],
            )
        )
    report.update(
        workshopEntries=info["count"],
        projectSha256=info["projectSha256"],
        galleryViews=len(angles),
        moonViews=len(lights["moon"]),
    )
    include(preview / (NAME + ".arkwork"), NAME + ".arkwork")
    include(D / (trial.name + "-ids.csv"), "实测/工坊与实建编号.csv")
    include(preview / "构件分区.csv", "实测/工坊构件分区.csv")
    include(D / "angles.json", "实测/机位.json")
    include(HERE.parent / "docs/white-ray-lingbo.md", "阅读说明.md")
    for i, title in enumerate(["海冠双翼", "曲桥迎宾"], 1):
        include(trial / f"{i:02d}.template", f"仅DevKit实验/{i:02d}-{title}.template")
    for file in ["master", "tide", "job", "plan", "theme", "source", "lights"]:
        include(trial / (file + ".json"), "仅DevKit实验/配方/" + file + ".json")
    for file in [
        "scene.json",
        "tide-compare.csv",
        "tide-compare.json",
        "names.json",
        "native/audit.json",
        "stability.json",
        "placement-events.jsonl",
        "walk-paths.json",
        "link-paths.json",
        "steps-paths.json",
        "walk-report.json",
        "steps-report.json",
        "link-report.json",
    ]:
        include(trial / file, "实测/" + file)
    for target, src in files.items():
        path = dest / target
        path.parent.mkdir(parents=True, exist_ok=True)
        copy2(src, path)
        assert digest(src) == digest(path)
    (dest / "实测/summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
    )
    template = (HERE / "tide_gallery.html").read_text(encoding="utf8")
    assert template.count("__GALLERY__") == 1
    (dest / "index.html").write_text(
        template.replace("__GALLERY__", json.dumps(data, ensure_ascii=False)),
        encoding="utf8",
    )
    print("Verified", len(files), "files", flush=True)
    archive(dest, dest.with_suffix(".zip"), dest.rglob("*"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("trial", type=Path)
    cli.add_argument("dest", type=Path)
    a = cli.parse_args()
    deliver(a.trial, a.dest)
