"""Recipe for a one-series, 21-piece ASA structure-skin test in TestMapArea.

The fixture stores class and variant references only. No external meshes or
materials are packaged here. The IDs used by a published cosmetic are assigned
elsewhere. Local tests identify the skin by its generated class path.
"""

from collections import Counter

ROOT = "/ArchitectAtelier"
SKIN = ROOT + "/Structure_Atelier.Structure_Atelier_C"
ITEM = ROOT + "/Item_Atelier.Item_Atelier_C"
TARGETS = {
    "Floor_Square": "Stone/Stone_Floor/Floor_Stone",
    "Ceiling_Square": "Stone/Stone_Ceiling/Ceiling_Stone",
    "Wall": "Stone/Stone_Wall/Wall_Stone",
    "DecorBox_Small": "DecorBox/StructureBP_DecorBox_Small",
}
TARGETS = {
    k: "/Game/PrimalEarth/Structures/" + path + "." + path.split("/")[-1] + "_C"
    for k, path in TARGETS.items()
}
BY_CLASS = {v: k for k, v in TARGETS.items()}


def sample(skin=SKIN, mod=0, series=0):
    entries = []

    def add(tag, v, x, y, z, pitch=0):
        entries.append(
            dict(
                structure=TARGETS[tag],
                loc=dict(x=x, y=y, z=z),
                rot=dict(pitch=pitch, yaw=0, roll=0),
                bIsFlipped=False,
                variant="None",
                skin=skin,
                skinId=mod,
                skinVariant=series,
                skinData=dict(
                    floatParams=[],
                    stringParams=["VRT^" + str(v)],
                    objectParams=[],
                    nameParams=[],
                ),
                colors=[],
                containerName="",
                miscEntryData="",
            )
        )

    for i, x in enumerate((150, 450)):
        for j, y in enumerate((0, -300, 300)):
            add("Floor_Square", 1 + (i + j) % 2, x, y, 0)
    for j, y in enumerate((-300, 0, 300)):
        add("Wall", 1 + j % 2, 600, y, 200)
        add("Wall", 2 - j % 2, 600, y, 500)
        add("Ceiling_Square", 1 + j % 2, 450, y, 650)
    for j, y in enumerate((-300, 0, 300)):
        for i, x in enumerate((367, 533)):
            add("DecorBox_Small", 2 * j + i + 1, x, y, 645, -90)
    return dict(
        dataVersion=1,
        name="Atelier-21",
        creator="ARK Architect",
        description="6 stone floors, 6 stone walls, 3 ceilings, 6 small decor boxes. Apply Template Skins once on completion.",
        miscData="",
        snapOverrides=[0],
        entries=entries,
    )


def basic(name):
    return "/Engine/BasicShapes/" + name + "." + name


def component(asset, size=(1, 1, 1), loc=(0, 0, 0), rot=(0, 0, 0), materials=()):
    return dict(
        mesh=basic(asset) if "/" not in asset else asset,
        scale=size,
        loc=loc,
        rot=rot,
        materials=list(materials),
    )


def control():
    """Basic geometry for repeatable visual and component checks, independent of any installed skin."""
    c = component
    return {
        "Floor_Square": [
            ("Inset", [c("Cube", (2.98, 2.98, 1.0))]),
            (
                "Medallion",
                [
                    c("Cube", (2.98, 2.98, 1.0)),
                    c("Cylinder", (1.70, 1.70, 0.03), (0, 0, 51)),
                ],
            ),
        ],
        "Wall": [
            (
                "Round",
                [
                    c("Cube", (0.13, 2.98, 2.98)),
                    c("Cylinder", (1.3, 1.3, 0.19), rot=(90, 0, 0)),
                ],
            ),
            (
                "Diamond",
                [
                    c("Cube", (0.13, 2.98, 2.98)),
                    c("Cube", (0.20, 1.15, 1.15), rot=(0, 0, 45)),
                ],
            ),
        ],
        "Ceiling_Square": [
            ("Panel", [c("Cube", (2.98, 2.98, 0.10))]),
            (
                "Canopy",
                [
                    c("Cube", (2.98, 2.98, 0.10)),
                    c("Cone", (1.8, 1.8, 0.64), (0, 0, 35)),
                ],
            ),
        ],
        "DecorBox_Small": [
            ("Orb", [c("Sphere", (0.62, 0.62, 0.62), (0, 0, 42))]),
            ("Prism", [c("Cube", (0.55, 0.55, 0.55), (0, 0, 42))]),
            ("Cone", [c("Cone", (0.62, 0.62, 0.80), (0, 0, 45))]),
            ("Tube", [c("Cylinder", (0.45, 0.45, 0.82), (0, 0, 45))]),
            (
                "Pearl",
                [
                    c("Cylinder", (0.08, 0.08, 0.48), (0, 0, 25)),
                    c("Sphere", (0.52, 0.52, 0.52), (0, 0, 68)),
                ],
            ),
            (
                "Belfry",
                [
                    c("Cone", (0.70, 0.70, 0.44), (0, 0, 39)),
                    c("Sphere", (0.37, 0.37, 0.37), (0, 0, 66)),
                ],
            ),
        ],
    }


def check_spec(spec, template):
    used = Counter()
    for e in template["entries"]:
        tag = BY_CLASS[e["structure"]]
        key, num = e["skinData"]["stringParams"][0].split("^")
        if key != "VRT" or not 1 <= int(num) <= len(spec[tag]):
            raise ValueError((tag, num))
        used[(tag, int(num))] += 1
    expected = {(tag, i + 1) for tag, vs in spec.items() for i in range(len(vs))}
    if set(used) != expected:
        raise ValueError("Missing variant coverage")
    return used


def external_path(ref):
    name = ref["ObjectPath"].rsplit(".", 1)[0]
    if not name.startswith("/DollhouseDeluxe/") or any(c in name for c in "\"'\\"):
        raise ValueError(name)
    return name + "." + name.rsplit("/", 1)[-1]


def surface_params(mat):
    out = {}
    for kind in ("FloatParams", "ColorParams", "TextureParams"):
        for param in mat[kind]:
            name, value = param["Key"], param["Value"]
            if not name or not name.replace(" ", "").replace("-", "").replace(",", "").isalnum():
                raise ValueError(name)
            if kind == "ColorParams":
                value = [float(value[k]) for k in "RGBA"]
            elif kind == "TextureParams":
                value = external_path(value)
            else:
                value = float(value)
            out.setdefault(kind, {})[name] = value
    return out


def reference_trial(index, klinger=False):
    """Only use a specific local source version. Store references and placement metadata,
    never import, duplicate, or distribute provider assets. No provider class is edited.
    """
    import json

    records = json.loads(index.read_text("utf-8-sig"))
    rows = {
        r["cid"]: r
        for r in records
        if r["id"] == 1375642 and str(r["version"]) == "9404233"
    }

    def lookup(tag, cid, num):
        assert cid in rows
        v = next(d for d in rows[cid]["props"]["SkinData"] if d["Tag"] == tag)[
            "Variants"
        ][num - 1]

        def vector(d):
            return tuple(d[k] for k in "XYZ")

        if any(v["RootRot"].values()):
            raise ValueError("Rotated roots require a separate composition check")
        components = []
        for c in v["Components"]:
            path = c["StaticMesh"]["AssetPathName"]
            assert path.startswith("/DollhouseDeluxe/") and '"' not in path
            rot = tuple(c["MeshRot"][k] for k in ("Pitch", "Yaw", "Roll"))
            materials, params = [], {}
            for slot, mat in enumerate(c["MaterialOverrides"]):
                overrides = surface_params(mat)
                if overrides:
                    params[str(slot)] = overrides
                ref = mat.get("MaterialOverride")
                materials.append(external_path(ref) if ref else None)
            # Flatten a variant's root translation exactly once. Original live
            # DH_Floor4 components sit at (0, 10, 11), not the mesh's (0, 0, 11).
            loc = tuple(c["MeshLoc"][k] + v["RootLoc"][k] for k in "XYZ")
            part = component(path, vector(c["MeshScale"]), loc, rot, materials)
            if params:
                part["params"] = params
            components.append(part)
        return (f"Source {cid} / {num}", components)

    groups = {
        "Floor_Square": [(48115, 32), (48119, 1)],
        "Ceiling_Square": [(48115, 9), (48115, 8)],
        "Wall": [(48117, 59), (48117, 54)],
        "DecorBox_Small": [
            (48121, 1),
            (48121, 13),
            (48119, 42),
            (48119, 39),
            (48119, 75),
        ],
    }
    result = {
        tag: [lookup(tag, s, v) for s, v in choices] for tag, choices in groups.items()
    }
    material = "/DollhouseDeluxe/Materials/RoseFlower_MI.RoseFlower_MI"
    if klinger:
        name = "/SkinKAWGreenHouse/Mesh/Skin_Rustic_Ceiling_GreenHouse.Skin_Rustic_Ceiling_GreenHouse"
        result["Ceiling_Square"][1] = ("Greenhouse", [component(name)])
        material = (
            "/SkinKAWGreenHouse/Material/Skin_KWood_Color_MIC.Skin_KWood_Color_MIC"
        )
    result["DecorBox_Small"].append(
        (
            "External surface",
            [component("Cube", (0.65, 0.65, 0.65), (0, 0, 40), materials=[material])],
        )
    )
    return result


def combine(spec, extra, template):
    """Append to a series without renumbering existing variants. Offset only this extra fixture."""
    from copy import deepcopy

    sub = deepcopy(template)
    check_spec(extra, sub)
    result = deepcopy(spec)
    for tag, variants in extra.items():
        result.setdefault(tag, []).extend(variants)
    for e in sub["entries"]:
        tag = BY_CLASS[e["structure"]]
        num = int(e["skinData"]["stringParams"][0].split("^")[1])
        e["skinData"]["stringParams"][0] = f"VRT^{len(spec.get(tag, ())) + num}"
    return result, sub


def both_sources(index):
    """Keep every established VRT number. Use the first two trial wings for a single completion pass."""
    from copy import deepcopy

    a = sample(mod=2, series=7301)
    b_source = reference_trial(index)
    linked, b = combine(control(), b_source, a)
    alt = reference_trial(index, True)
    linked["Ceiling_Square"].append(alt["Ceiling_Square"][1])
    linked["DecorBox_Small"].append(alt["DecorBox_Small"][-1])
    # 3 ceilings per wing leave room for the fifth distinct look.
    b["entries"][14]["skinData"]["stringParams"] = ["VRT^5"]
    # Grounded rose bushes and a lamp, with pendants in separate bays.
    for i, x, y, z, angle in [
        (15, 450, -300, 645, -90),
        (16, 450, 300, 645, -90),
        (17, 475, 0, 50, 90),
        (18, 150, -300, 50, 90),
        (19, 150, 300, 50, 90),
        (20, 150, 0, 50, 90),
    ]:
        b["entries"][i]["loc"] = dict(x=x, y=y, z=z)
        b["entries"][i]["rot"]["pitch"] = angle
    last = deepcopy(b["entries"][20])
    last["loc"] = dict(x=300, y=0, z=50)
    last["skinData"]["stringParams"] = ["VRT^13"]
    b["entries"].append(last)
    # Share the edge, align origins, and keep a valid ground reference in front.
    for wing, shift in ((a, -300), (b, 600)):
        for e in wing["entries"]:
            e["loc"]["y"] += shift
    a["entries"] += b["entries"]
    a.update(
        name="Atelier-43",
        description="Local two-provider trial. 43 pieces and 26 variations. One template skin.",
    )
    check_spec(linked, a)
    return linked, a
