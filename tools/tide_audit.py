"""Validate both actual hammer passes, the art comparisons and walkability."""

import argparse
from pathlib import Path
from math import dist
from hashlib import sha256
import json
from tide_compare import index_actors, meshes, delta, REFERENCE
from tide_publish import BASE, read

LUNA = BASE / "manta-pie/rayLuna1/fit2"


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def luna_check(old, now, rooms, source):
    orig, oo = index_actors(old, "native")
    new, on = index_actors(now, "native")
    pairs = [(i, i) for i in range(365)] + [
        (source[v["side"]]["ids"][v["local"]], v["host"]) for v in rooms
    ]
    assert (
        len(rooms) == 56
        and len(dict(pairs)) == 421
        and len({j for _, j in pairs}) == 421
    )
    assert {i for i, _ in pairs[365:]} == {
        i
        for s in source
        for i, z in zip(s["ids"], s["zones"])
        if "观星卧房" in z or "临海茶室" in z
    }
    errors = []
    for i, j in pairs:
        a, b = orig[i], new[j]
        assert a["cl"] == b["cl"] and a["colors"] == b["colors"]
        assert [s for s in a["skinStrings"] if s.startswith("BSE^")] == [
            s for s in b["skinStrings"] if s.startswith("BSE^")
        ]
        before, after = meshes(i, a, oo), meshes(j, b, on)
        assert before and after
        for x, y in zip(before, after, strict=True):
            assert x["asset"] == y["asset"] and x["colors"] == y["colors"]
            d = delta(x, y)
            assert d[0] < 0.05 and d[1] < 0.05 and d[2] < 0.0005
            errors.append(d)
        for x, y in zip(a["visible"], b["visible"], strict=True):

            def slots(obj):
                return [
                    m.rsplit(".", 1)[-1].rsplit("_", 1)[0] for m in obj["materials"]
                ]

            assert slots(x) == slots(y)
    return dict(
        hall=365,
        roomPieces=len(rooms),
        matched=len(pairs),
        maxErrorCm=max(d[0] for d in errors),
    )


def audit(trial):
    scene = read(trial / "scene.json")
    assert (
        scene["state"] == "complete"
        and scene["defaultCollision"]
        and not scene["diagnostic"]
    )
    assert not scene["moves"] and scene["stageCount"] == 2
    snap = read(trial / "native/audit.json")
    stored = read(trial / "source.json")
    structure, origin = index_actors(snap, "native")
    assert (
        len(structure)
        == scene["total"]
        == snap["meta"]["n"]
        == snap["meta"]["visible"]
        == snap["meta"]["withVrt"]
    )
    assert len(set(a["name"] for a in structure.values())) == len(structure)
    shell = read(trial / "tide.json")
    geom = read(trial / "tide-compare.json")
    assert (
        geom["trialSha256"] == digest(trial / "native/audit.json")
        and geom["mappingSha256"] == digest(trial / "tide.json")
        and geom["referenceSha256"] == digest(REFERENCE)
    )
    assert geom["passed"] and geom["totals"]["fullOK"] == 844
    assert all(not x["unselected"] for x in geom["coverage"].values())
    adjusted = [
        i
        for group in shell["groups"]
        if any(group.get("shift", []))
        for i in group["sourceIds"]
    ]
    assert len(adjusted) == 12 and all(
        r.get("shift", [0, 0, -128]) == [0, 0, -128] for r in shell["groups"]
    )
    unchanged = luna_check(
        read(LUNA / "native/audit.json"),
        snap,
        shell["rooms"],
        read(LUNA / "source.json"),
    )
    passes = []
    for j, (run, s) in enumerate(zip(scene["stages"], stored, strict=True)):
        assert (
            run["method"] == "menu"
            and run["nativeRoundtrip"]
            and run["autoObserved"]
            and run["weapon"] == "WeapBaseClipboardAndHammer_C"
        )
        assert (
            run["templateClicks"] == run["acceptClicks"] == run["fireCount"] == 1
            and run["accepted"]
            and run["selected"]
        )
        assert (
            run["nativeCount"]
            == run["count"]
            == len(s["ids"])
            == run["comparison"]["matched"]
        )
        assert not any(
            [
                run["invalidSkins"],
                run["issues"],
                run["moves"],
                run["changedOnUpload"],
                run["comparison"]["missing"],
                run["comparison"]["unexpected"],
            ]
        )
        assert (
            not run["comparison"]["cosmeticDifferences"]
            and not run["comparison"]["skinVariantDifferences"]
        )
        assert run["displacement"] < 0.08 and run["snapped"] == bool(j)
        assert dist([x - y for x, y in zip(run["origin"], origin)], s["offset"]) < 0.08
        assert all(x["series"] == [7301] for x in run["skinChecks"])
        assert {i for row in run["skinChecks"] for i in row["ids"]} == set(s["ids"])
        for i, want in zip(s["ids"], s["template"]["entries"], strict=True):
            a = structure[i]
            assert (
                a["skin"] == want["skin"]
                and a["cl"] == want["structure"]
                and not a["hidden"]
                and a["visible"]
            )
            assert (
                a["colors"] == want["colors"]
                and a["skinStrings"] == want["skinData"]["stringParams"]
            )
            assert a["cosmeticVariant"] == want["skinVariant"] == 7301
        passes.append(
            dict(
                file=j + 1,
                built=run["count"],
                snapped=run["snapped"],
                errorCm=run["displacement"],
                offset=s["offset"],
                presses=run["fireCount"],
                templateClicks=run["templateClicks"],
                confirmations=run["acceptClicks"],
                speed=run["timing"]["rate"],
                sha256=digest(trial / f"{j + 1:02d}.template"),
            )
        )
    count = len(structure)
    boxes = sum("DecorBox" in a["cl"] for a in structure.values())
    lights = sum(len(r["items"]) for r in shell["lighting"])
    for host in shell["lighting"]:
        a = structure[host["host"]]
        assert len(a["visible"]) == len(host["items"])
    routes = []
    for name in ("walk", "link", "steps"):
        walking = read(trial / (name + "-report.json"))
        assert walking["passed"] and walking["inputSha256"] == digest(
            trial / (name + "-paths.json")
        )
        assert (
            walking["origin"] == list(origin)
            and walking["profile"] == "PlayerPawnCapsule"
        )
        for r in walking["routes"]:
            assert (
                r["passed"]
                and r["samples"] == r["walkable"]
                and r["clear"] == r["segments"]
            )
            routes.append(dict(route=r["id"], floor=r["walkable"], clear=r["clear"]))
    assert len(routes) == 6
    return dict(
        trial=trial.name,
        engine=scene["engine"],
        defaultCollision=True,
        passes=passes,
        count=count,
        decor=boxes,
        bse=snap["meta"]["withBse"],
        visibleMeshes=sum(len(x["visible"]) for x in structure.values()),
        unchanged=unchanged,
        originalArt=844,
        originalPositions=844 - len(adjusted),
        lowered=sorted(adjusted),
        accentHosts=len(shell["lighting"]),
        accentModels=lights,
        walks=routes,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("trial", type=Path)
    folder = cli.parse_args().trial
    result = audit(folder)
    print(result)
    (folder / "tide-summary.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf8"
    )
