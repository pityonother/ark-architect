"""Build an append-only theme and native hammer inputs for the signed palace."""

from collections import Counter
from copy import deepcopy
import json
from pathlib import Path

if __package__:
    from . import atelier_plan as plan, atelier_coverage as coverage, rose_study as rose
else:
    import atelier_plan as plan, atelier_coverage as coverage, rose_study as rose


def xyz(obj):
    return [obj[k] for k in "XYZ"]


def rot(obj):
    return [obj[k] for k in ("Pitch", "Yaw", "Roll")]


def source_parts(variant):
    root = rot(variant["RootRot"])
    offset = xyz(variant["RootLoc"])
    components = []
    for c in variant["Components"]:
        mesh = c["StaticMesh"]["AssetPathName"]
        assert mesh.startswith("/DollhouseDeluxe/") and '"' not in mesh
        t, r = xyz(c["MeshLoc"]), rot(c["MeshRot"])
        if any(root):
            # Only the two flat columns rotate, both with an identity child.
            if any(t + r) or root != [0, 0, 90]:
                raise ValueError("unverified nested transform")
            r = root
        mats, params = [], {}
        for i, m in enumerate(c["MaterialOverrides"]):
            mats.append(
                plan.external_path(m["MaterialOverride"])
                if m["MaterialOverride"]
                else None
            )
            if attrs := plan.surface_params(m):
                params[str(i)] = attrs
        part = plan.component(
            mesh, xyz(c["MeshScale"]), [a + b for a, b in zip(t, offset)], r, mats
        )
        if params:
            part["params"] = params
        for fx in c["ParticleSystems"]:
            path = fx["ParticleSystem"]["AssetPathName"]
            assert (
                path.startswith(
                    ("/DollhouseDeluxe/Effects/", "/Game/PrimalEarth/Effects/")
                )
                and '"' not in path
            )
            attrs = plan.surface_params(dict(TextureParams=[], **fx))
            part.setdefault("particles", []).append(
                dict(
                    path=path,
                    loc=xyz(fx["Loc"]),
                    scale=xyz(fx["Scale"]),
                    rot=rot(fx["Rot"]),
                    params=attrs,
                )
            )
        components.append(part)
    return components


def prepare(folder, route="original"):
    work = Path(__file__).resolve().parents[1]
    counts, variants = coverage.palace()
    src = rose.pristine(rose.DEFAULT_PAIR)
    original = rose.study.original(src)
    catalog = rose.load(work / "snap/catalog.json")["classes"]
    spec, _ = plan.both_sources(work / "output/skins/index/registrations.json")
    spec = json.loads(json.dumps(spec))
    mapping = {}
    appended = 0
    for key, v in sorted(variants.items()):
        _, cid, tag, num = key
        label = f"Source {cid} / {num}"
        group = spec.setdefault(tag, [])
        found = [i for i, (n, _) in enumerate(group) if n == label]
        parts = source_parts(v)
        if found:
            (i,) = found
            saved = deepcopy(parts)
            for part in saved:
                part.pop("particles", None)
            if saved != group[i][1]:
                raise ValueError(label)
            group[i][1] = parts
        else:
            i = len(group)
            group.append([label, parts])
            appended += 1
        mapping[key] = i + 1
    assert appended == 41 and sum(map(len, spec.values())) == 67
    if route == "original":
        job = rose.study.source_pair(src, folder.name)
    elif route == "garden":
        job = rose.study.garden_pair(src, folder.name)
        job["anchors"] = [0, 8]
    else:
        raise ValueError(route)
    job.update(
        how=["menu", "menu"],
        labSpeed="quick",
        useExactItem=True,
        version="atelier-" + route,
    )
    used = Counter()
    classes = {}
    unchanged = []
    for j, part in enumerate(job["parts"]):
        part["template"].update(
            name=f"Atelier Palace {j + 1}",
            description="Local DevKit. Complete using Template Skins once.",
        )
        for i, e in zip(part["ids"], part["template"]["entries"], strict=True):
            assert e == original[i]
            if e["skin"] == "None":
                unchanged.append(i)
                continue
            tag = (
                "DecorBox_Small"
                if e["structure"] == coverage.BOX
                else catalog[e["structure"]]["tag"]
            )
            classes[tag] = e["structure"]
            key = (
                e["skinId"],
                e["skinVariant"],
                tag,
                int(e["skinData"]["stringParams"][0][4:]),
            )
            used[key] += 1
            e.update(skin=plan.SKIN, skinId=2, skinVariant=7301)
            e["skinData"]["stringParams"] = [f"VRT^{mapping[key]}"]
            assert all(
                e[k] == original[i][k]
                for k in e
                if k not in ("skin", "skinId", "skinVariant", "skinData")
            )
    assert used == counts and len(unchanged) == 201 and set(classes) == set(spec)
    assert not set(classes.values()).intersection(
        original[i]["structure"] for i in unchanged
    )
    folder.mkdir(parents=True, exist_ok=False)
    for name, obj in (
        ("job", job),
        ("spec", spec),
        ("classes", classes),
        (
            "baseline",
            dict(
                bare=unchanged,
                variants=[
                    dict(source=k, new=n, count=counts[k]) for k, n in mapping.items()
                ],
            ),
        ),
    ):
        rose.dump(folder / (name + ".json"), obj)
    print(
        len(classes),
        len(mapping),
        appended,
        len(unchanged),
        [len(p["ids"]) for p in job["parts"]],
    )


if __name__ == "__main__":
    import sys

    prepare(Path(sys.argv[1]), *sys.argv[2:])
