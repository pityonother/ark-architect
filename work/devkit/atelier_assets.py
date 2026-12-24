"""Asset authoring side of the local Atelier DevKit experiment.

Run in the 5.8.3 editor with this DevKit module directory on sys.path.
All writes go under /ArchitectAtelier. Only run in a new or backed-up project.
Existing profile IDs are not edited as part of an ordinary sample run.
"""

import unreal as u
from atelier_plan import ROOT, ITEM, SKIN, TARGETS


def obj(path):
    return u.load_object(None, path + "." + path.rsplit("/", 1)[-1])


def cname(o):
    return o.get_path_name() if o else None


def bpclass(path):
    return u.load_class(None, path + "." + path.rsplit("/", 1)[-1] + "_C")


def getbp(name, parent):
    path = ROOT + "/" + name
    if u.EditorAssetLibrary.does_asset_exist(path):
        asset = obj(path)
        if not isinstance(asset, u.Blueprint) or cname(asset) != path + "." + name:
            raise ValueError(path)
        return asset
    cls = bpclass(parent)
    assert cls, parent
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", cls)
    bp = u.AssetToolsHelpers.get_asset_tools().create_asset(
        name, ROOT, u.Blueprint, factory
    )
    if not bp:
        raise RuntimeError(name)
    u.BlueprintEditorLibrary.compile_blueprint(bp)
    return bp


def default(bp):
    return u.get_default_object(bp.generated_class())


def compile_save(bp):
    assert cname(bp).startswith(ROOT + "/")
    u.BlueprintEditorLibrary.compile_blueprint(bp)
    try:
        status = str(bp.get_editor_property("status"))
    except Exception:
        status = str(bp.wc_get_property_value("Status"))
    if "UP_TO_DATE" not in status.upper():
        raise RuntimeError((cname(bp), status))
    if not u.EditorAssetLibrary.save_loaded_asset(bp, False):
        raise RuntimeError("save " + cname(bp))
    return status


def new_assets():
    struct = getbp(
        "Structure_Atelier",
        "/Game/PrimalEarth/Structures/Skins/StructureCosmeticBase_MultiSwap",
    )
    item = getbp(
        "Item_Atelier",
        "/Game/PrimalEarth/Structures/Skins/PrimalItemStructureCosmeticGeneric",
    )
    mpath = ROOT + "/ModDataAsset_ArchitectAtelier"
    if not u.EditorAssetLibrary.does_asset_exist(mpath):
        mda = u.EditorAssetLibrary.duplicate_asset(
            "/cfeditor/ModTemplates/BlankMod/ModDataAsset_BlankMod", mpath
        )
    else:
        mda = obj(mpath)
    pgd = getbp(
        "PrimalGameData_BP_ArchitectAtelier",
        "/Game/PrimalEarth/CoreBlueprints/PrimalGameDataARKNX_BP",
    )
    assert all(cname(o).startswith(ROOT + "/") for o in (mda, struct, item, pgd))
    return struct, item, mda, pgd


def property_text(v, rot=False):
    return (
        "("
        + ",".join(
            k + "=" + str(float(n))
            for k, n in zip(("Pitch", "Yaw", "Roll") if rot else "XYZ", v)
        )
        + ")"
    )


def override_text(values):
    items = []
    for kind, params in values.items():
        pairs = []
        for key, value in params.items():
            if kind == "TextureParams":
                asset = u.load_object(None, value)
                assert asset and asset.get_path_name() == value
                raw = asset.get_class().get_path_name() + "'" + value + "'"
            elif kind == "FloatParams":
                raw = str(float(value))
            elif kind == "ColorParams":
                raw = (
                    "("
                    + ",".join(f"{k}={float(v)}" for k, v in zip("RGBA", value))
                    + ")"
                )
            else:
                raise ValueError(kind)
            pairs.append(f'("{key}",{raw})')
        items.append(kind + "=(" + ",".join(pairs) + ")")
    return "".join("," + item for item in items)


def mesh_text(c):
    size, loc, rot = (
        property_text(c["scale"]),
        property_text(c["loc"]),
        property_text(c["rot"], True),
    )
    asset = c["mesh"]
    extra = ""
    if c.get("particles"):
        particles = []
        for part in c["particles"]:
            fx = part["path"]
            particles.append(
                f'(ParticleSystem="{fx}",Loc={property_text(part["loc"])},Rot={property_text(part["rot"], True)},Scale={property_text(part["scale"])}{override_text(part["params"])})'
            )
        extra = ",ParticleSystems=(" + ",".join(particles) + ")"
    if c.get("materials"):
        mats = []
        for idx, value in enumerate(c["materials"]):
            raw = "None"
            if value:
                material = u.load_object(None, value)
                assert material and material.get_path_name() == value, value
                raw = material.get_class().get_path_name() + "'" + value + "'"
            attrs = override_text(c.get("params", {}).get(str(idx), {}))
            mats.append("(MaterialOverride=" + raw + attrs + ")")
        extra += ",MaterialOverrides=(" + ",".join(mats) + ")"
    return f'(StaticMesh="{asset}",MeshLoc={loc},MeshRot={rot},MeshScale={size}{extra})'


def build_data(spec):
    data = []
    for tag, variants in spec.items():
        items = []
        for label, components in variants:
            parts = ",".join(mesh_text(c) for c in components)
            items.append('(Name="' + label + '",Components=(' + parts + "))")
        m = variants[0][1][0]
        raw = (
            '(Tag="'
            + tag
            + '",Mesh="'
            + m["mesh"]
            + '",MeshScale='
            + property_text(m["scale"])
            + ",MeshLoc="
            + property_text(m["loc"])
            + ",MeshRot="
            + property_text(m["rot"], True)
            + ",Variants=("
            + ",".join(items)
            + "))"
        )
        row = u.PrimalStructureSkinData()
        row.import_text(raw)
        assert len(row.variants) == len(items) and str(row.tag) == tag, (
            row.export_text()[:300]
        )
        for q, (_, parts) in zip(row.variants, variants):
            assert len(q.components) == len(parts)
            for component, part in zip(q.components, parts):
                assert part["mesh"] in component.export_text()
                for particle in part.get("particles", []):
                    assert particle["path"] in component.export_text(), (
                        component.export_text()
                    )
                for name in part["materials"]:
                    if name:
                        assert name in component.export_text(), component.export_text()
                for values in part.get("params", {}).values():
                    for params in values.values():
                        for key in params:
                            assert key in component.export_text(), key
        data.append(row)
    return data


CID = 7301


def configure(spec):
    if not u.Paths.project_mods_dir() or not ROOT == "/ArchitectAtelier":
        raise ValueError("check plugin root")
    if u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world():
        raise RuntimeError("author only outside PIE")
    data = build_data(spec)
    struct, item, mda, pgd = new_assets()
    assert (
        cname(struct.generated_class()) == SKIN
        and cname(item.generated_class()) == ITEM
    )
    for o in [struct, item, mda, pgd]:
        o.modify()
    default(item).set_editor_property("StructureToBuild", struct.generated_class())
    default(item).set_editor_property("DescriptiveNameBase", "Architect Atelier")
    s = default(struct)
    s.set_editor_property("ConsumesPrimalItem", item.generated_class())
    s.set_editor_property("DescriptiveName", "Architect Atelier")
    s.set_editor_property(
        "StructureSkinSupportedStructures",
        [u.load_class(None, p) for p in TARGETS.values()],
    )
    s.set_editor_property("SkinData", data)
    info = {}
    for o in (item, struct):
        info[o.get_name()] = compile_save(o)
    entry = u.CustomCosmeticModObjectSkinEntry()
    raw = f'(CustomCosmeticSkinDescriptiveName="Architect Atelier",CosmeticID={CID},ApplyToClasses=("/Game/PrimalEarth/Structures/Skins/PrimalItemStructureSkinGeneric.PrimalItemStructureSkinGeneric_C","/Script/ShooterGame.PrimalStructure"),ModSkinItem="{ITEM}",ModSkinStructure="{SKIN}",bCosmeticApplyAsItemSkin=False)'
    entry.import_text(raw)
    assert SKIN in entry.export_text() and ITEM in entry.export_text()
    mda.set_editor_property("ModName", "ArchitectAtelier")
    mda.set_editor_property(
        "ModDescription", "Architect Atelier - one structure cosmetic. Local test."
    )
    mda.set_editor_property("ModCustomCosmeticEntries", [entry])
    # The cosmetic registration is soft. Keep our two classes resident as long as
    # the editor test game data is in use, without loading external skin classes.
    mda.set_editor_property(
        "ExtraResources", [item.generated_class(), struct.generated_class()]
    )
    assert u.EditorAssetLibrary.save_loaded_asset(mda, False)
    default(pgd).set_editor_property("AdditionalModDataAsset", mda)
    info["pgd"] = compile_save(pgd)
    info["mda"] = mda.mod_custom_cosmetic_entries[0].export_text()
    info["audit"] = audit()
    return info


def upgrade_palace(spec, classes, *, write=False):
    """Validate the backed-up Atelier sample or extend it without changing its IDs."""
    if u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world():
        raise RuntimeError("在 PIE 结束后再核对资产")
    if u.EditorLoadingAndSavingUtils.get_dirty_content_packages():
        raise RuntimeError("先处理编辑器里尚未保存的内容")
    if (
        set(classes) != set(spec)
        or len(spec) != 19
        or sum(map(len, spec.values())) != 67
    ):
        raise ValueError("期待绯蔷宫的 19 种标签、67 个选项")
    original = audit()
    expected = {k: len(rows) for k, rows in spec.items()}
    data = build_data(spec)
    asset = obj(ROOT + "/Structure_Atelier")
    current = default(asset).get_editor_property("SkinData")
    if original["variants"] == expected and set(original["supported"]) == set(
        classes.values()
    ):
        if [r.export_text() for r in current] != [r.export_text() for r in data]:
            raise ValueError("同名资产的变体数据已不同，保留现场")
        return original
    if original["variants"] != dict(
        Floor_Square=4, Ceiling_Square=5, Wall=4, DecorBox_Small=13
    ):
        raise ValueError("不覆盖未知版本")
    previous = {str(r.tag): r for r in current}
    for row in data:
        old = previous.get(str(row.tag))
        if (
            old
            and [str(v.name) for v in old.variants]
            != [str(v.name) for v in row.variants][: len(old.variants)]
        ):
            raise ValueError("原有变体编号不匹配")
    targets = [u.load_class(None, p) for p in classes.values()]
    if not all(targets) or not set(original["supported"]).issubset(classes.values()):
        raise ValueError("底层类未加载完整")
    if not write:
        return dict(planned=expected, previous=original)
    asset.modify()
    s = default(asset)
    s.set_editor_property("StructureSkinSupportedStructures", targets)
    s.set_editor_property("SkinData", data)
    compile_save(asset)
    return upgrade_palace(spec, classes)


def audit():
    struct, item, mda, pgd = [
        obj(ROOT + "/" + name)
        for name in (
            "Structure_Atelier",
            "Item_Atelier",
            "ModDataAsset_ArchitectAtelier",
            "PrimalGameData_BP_ArchitectAtelier",
        )
    ]
    s = default(struct)
    assert cname(s.get_editor_property("ConsumesPrimalItem")) == ITEM
    assert cname(default(item).get_editor_property("StructureToBuild")) == SKIN
    assert default(pgd).get_editor_property("AdditionalModDataAsset") == mda
    assert len(mda.mod_custom_cosmetic_entries) == 1
    assert SKIN in mda.mod_custom_cosmetic_entries[0].export_text()
    return dict(
        skin=cname(struct.generated_class()),
        item=cname(item.generated_class()),
        mod=str(mda.mod_name),
        supported=[
            cname(v) for v in s.get_editor_property("StructureSkinSupportedStructures")
        ],
        variants={
            str(r.tag): len(r.variants) for r in s.get_editor_property("SkinData")
        },
        statuses=[str(o.status) for o in (struct, item, pgd)],
    )
