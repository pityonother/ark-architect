"""Read original ASA DevKit tagged properties, including inherited snap arrays.

Works on uncooked assets only. Does not write to or start DevKit. Intended for
ASA DevKit 101.4.350.866339 (UE 5.8.3) with older uncooked data still present.
"""
import argparse
import json
import math
from pathlib import Path
import re
import struct
import sys

HERE = Path(__file__).resolve().parent
DEFAULT_ROOT = Path(r"C:\ADK101\Projects\ShooterGame\Content")

# Preserve original property names for inspection. Absence means that this
# class and its Blueprint ancestors did not serialize an override. It does NOT
# imply that the underlying native class sets the field to false or zero.
PLACEMENT_FIELDS = {
    "Bool": """bEnforceStructureLinkExactRotation bRequiresSnapping bIsFloor bIsWall bIsFoundation bIsFenceFoundation
        bAllowSnapRotation bIsFlippable bSnapRequiresPlacementOnGround
        bSnappingRequiresNearbyFoundation bForcePlacingOnGround bRequireFreePrimarySnappedStructure
        bUseFenceFoundation bFoundationRequiresGroundTrace bForceSnappedStructureToGround
        bForceGroundForFoundation bOnlyFoundationIfSnappedToFoundation bRequiresGroundedPlacement
        bPlacingOnGroundRequiresNoStructure bRequiresPlacementOnStructureFloors
        bTakeAnythingAsGround bAbsoluteTakeAnythingAsGround bForcePlacingOnVerticalGround
        bUseEncroachmentExtentsForGroundHeight bTakeGroundNormalDirectly
        bRequiresPlacingOnWall bDisablePlacementOnStructureFloors bGroundRequiresPlacementOnStructures
        bAllowSnapOntoSameLocation bDontCheckSnapsForObstruction bTakeGroundNormal
        bPlacementAdjustHeight bPlacementChooseRotation bUseAdvancedRotationPlacement
        bAdjustPlacementIfCollide bUsePlacementCollisionCheck bUseMeshOverlapInsteadOfEncroachmentPoints
        bUseLenientWorldGeoObstructionCheck bDisableEncroachmentCheck bForceCheckNearbyEnemyFoundation
        bOnlyAllowPlacementInWater bPreventPlacementInWater bUseBPOverrideAllowSnapByClassAndTags
        bUseBPOverrideAllowSnapByTypeFlags bUseBPOverrideSnapTargetAllowSnapPoint
        bUseSnapFromPlacementOverrideEvenWhenNotSnapped bAlignToSaddleWhenPlacing""".split(),
    "Float": """PlacementAdjustHeightLimitDown PlacementAdjustHeightLimitUp
        MaximumFoundationSupport2DBuildDistance AdditionalFoundationSupportDistanceForLinkedStructures
        PlacementFloorCheckZExtent PlacementFloorCheckZExtentUp PlacementYawOffsetIncrement
        PlacementMaxRange PlacementMaxZDelta WaterPlacementMinimumWaterHeight""".split(),
    "Struct": """PlacementEncroachmentBoxExtent PlacementEncroachmentCheckOffset
        PlacementTraceScale GroundEncroachmentCheckLocationOffset PlacementHitLocOffset
        WorldGeoCheckExtraBoxExtent PlacementTraceRotOffset PlacementRotOffset SnappingRotationOffset
        PlacementCollisionAdjustmentBuffer SnapAlternatePlacementTraceScale""".split(),
    "Array": """AllowSnapRotationForTags EncroachmentCheckIgnoreStructureTypeTags
        SecondaryStructureTags AllowPlacingOnFloorClasses PreventPlacingOnFloorClasses
        PreventReplacementOfStructureClassTypes""".split()
}


def i32(b, i):
    return struct.unpack_from("<i", b, i)[0]


def fname(s):
    return struct.pack("<ii", s, 0)


def classpath(package):
    return package + "." + package.rsplit("/", 1)[1] + "_C"


def path_to_asset(root, package):
    if not re.fullmatch(r"/Game/[\w /-]+", package):
        raise ValueError(f"Bad object path {package}")
    return root / (package[6:] + ".uasset")


class Asset:
    """Read only named properties on structure blueprints and snap point data."""
    def __init__(self, data):
        self.data = data
        pos = data.index(b"/Game/") - 4
        self.header_size = i32(data, 44 if i32(data, 4) == -9 else pos - 4)
        pos += i32(data, pos) + 8
        count, offset = struct.unpack_from("<ii", data, pos)
        if not (0 < offset < self.header_size <= len(data) and 0 < count < 250000):
            raise ValueError("Bad package summary")
        self.names = []
        for _ in range(count):
            length = i32(data, offset)
            assert 0 < abs(length) <= 4096, length
            width = length if length > 0 else -2 * length
            text = data[offset + 4:offset + 4 + width]
            self.names.append(text.decode("utf-8" if length > 0 else "utf-16-le").rstrip("\0"))
            offset += width + 8
        self.index = {name: index for index, name in enumerate(self.names)}
        self.soft_count, self.soft_offset = struct.unpack_from("<ii", data, pos + 8)
        pos = pos + 28 + i32(data, pos + 16)
        ne, exp, ni, imp = struct.unpack_from("<4i", data, pos)
        if ni < 1 or (exp - imp) != 40 * ni:
            raise ValueError(f"Unexpected import table {ni} entries {exp-imp} bytes")
        self.imports = {}
        for j in range(ni):
            offset = imp + j * 40
            name = self.read_name(offset + 20)
            cls = self.read_name(offset + 8)
            outer = i32(data, offset + 16)
            self.imports[-j - 1] = (cls, name, outer)
        self.cdo = None
        # Some UE5 package summaries include additional tables before DependsOffset.
        offsets = struct.unpack_from("<8i", data, pos + 16)
        stride = next((s for s in [96,100,104,108,112] if exp + ne*s in offsets), None)
        if stride:
            for j in range(ne):
                row = exp + j*stride
                if not self.read_name(row + 16).startswith("Default__"):
                    continue
                size, start = struct.unpack_from("<qq", data, row + 28)
                if start < self.header_size or size <= 0 or start+size > len(data):
                    raise ValueError("CDO outside export data")
                self.cdo = (start, start+size)
                break

    def read_name(self, offset):
        index, number = struct.unpack_from("<ii", self.data, offset)
        if number:
            return f"{self.names[index]}_{number - 1}"
        return self.names[index]

    def object_ref(self, idx):
        if idx not in self.imports:
            return None
        cls, name, outer = self.imports[idx]
        if outer not in self.imports:
            return None
        return self.imports[outer][1] + "." + name

    def soft_ref(self, idx):
        if not 0 <= idx < self.soft_count:
            return None
        pos = self.soft_offset
        for _ in range(idx):
            length = i32(self.data, pos + 16)
            pos += 20 + (length if length >= 0 else -2 * length)
        return self.read_name(pos) + "." + self.read_name(pos + 8)

    def field(self, key, kind, start=None, end=None):
        if key not in self.index or kind not in self.index:
            return -1
        return self.data.find(fname(self.index[key]) + fname(self.index[kind]),
                              self.header_size if start is None else start, end)

    def parse(self, key, kind, start=None, end=None, default=None):
        i = self.field(key, kind + "Property", start, end)
        if i == -1:
            return default
        b = self.data
        if kind == "Name":
            return self.read_name(i + 25)
        if kind == "Object":
            return self.object_ref(i32(b, i + 25))
        if kind == "Int":
            return i32(b, i + 25)
        if kind == "Float":
            value = struct.unpack_from("<f", b, i + 25)[0]
            assert math.isfinite(value)
            return int(value) if value == int(value) else value
        if kind == "Bool":
            return bool(b[i + 24] & 17)
        if kind == "Struct":
            size = i32(b, i + 44) if i32(b, i + 16) == 1 else i32(b, i + 16)
            if size == 12:
                return list(struct.unpack_from("<3i", b, i + 49))
            if size == 24:
                vec = struct.unpack_from("<3d", b, i + 49)
                assert all(math.isfinite(x) and abs(x) < 1e7 for x in vec), (key, vec)
                return [int(x) if x == int(x) else x for x in vec]
            raise ValueError(f"{key} has unexpected size {size}")
        if kind == "Array":
            new = i32(b, i + 16) == 1
            index = i + (37 if new else 33)
            count = i32(b, index)
            size = i32(b, i + (32 if new else 16))
            if not count:
                return []
            if count * 8 + 4 == size:
                return [self.read_name(index + 4 + j * 8) for j in range(count)]
            if count * 4 + 4 == size:
                inner = self.read_name(i + (20 if new else 24))
                reader = self.soft_ref if inner == "SoftObjectProperty" else self.object_ref
                return [reader(i32(b, index + 4 + j * 4)) for j in range(count)]
            return []
        raise NotImplementedError(kind)

    def placement_rules(self):
        if not self.cdo:
            return {}
        out = {}
        for kind, fields in PLACEMENT_FIELDS.items():
            for field in fields:
                value = self.parse(field, kind, *self.cdo)
                if value is not None:
                    out[field] = value
        return out

    def snap_points(self):
        origin = self.field("SnapPoints", "ArrayProperty", *(self.cdo or ()))
        if origin < 0:
            return None
        b = self.data
        new = i32(b, origin + 16) == 1
        index = origin + (61 if new else 33)
        count = i32(b, index)
        end = index + i32(b, origin + (56 if new else 16))
        if not (0 <= count <= 10000 and index < end <= len(b)):
            raise ValueError(f"Bad SnapPoints header {origin}, {end}, {count}")
        offsets = []
        i = index
        while (i := self.field("SnapPointDescription", "NameProperty", i, end)) >= 0:
            offsets.append(i)
            i += 25
        if len(offsets) != count:
            raise ValueError(f"SnapPoints array has {count} points, found {len(offsets)}")
        points = []
        for start, stop in zip(offsets, offsets[1:] + [end]):
            def f(key, kind, default=None):
                return self.parse(key, kind, start, stop, default)
            pt = {
                "name": f("SnapPointDescription", "Name"),
                "p": f("PointLocOffset", "Struct"),
                "r": f("PointRotOffset", "Struct"),
                "to": f("bAttachToPoint", "Bool", False),
                "from": f("bAttachFromPoint", "Bool", False),
                "group": f("SnapPointMatchGroup", "Int", 0),
                "extraGroup": f("ExtraSnapPointMatchGroup", "Struct", [0,0,0]),
                "allow": f("ToPointSnapTypeFlags", "Int", 0),
                "deny": f("ToPointSnapTypeExcludeFlags", "Int", 0),
                "extraAllow": f("ExtraSnapTypeFlags", "Struct", [0,0,0]),
                "extraDeny": f("ExtraSnapTypeExcludeFlags", "Struct", [0,0,0]),
                "tag": f("SnapTag", "Name", "None"),
            }
            if not pt["p"] or not pt["r"]:
                raise ValueError(f"Missing transform in {pt['name']}")
            for direction in ["To", "From"]:
                for kind in ["Tags", "Types"]:
                    for mode in ["Include", "Exclude"]:
                        val = f(f"Snap{direction}Structure{kind}To{mode}", "Array")
                        if val:
                            pt[f"{direction.lower()}{mode}{kind}"] = val
            for key, prop in [("high", "bHighPriorityAttachToPoint"),
                              ("single", "bSnapToOnlyAllowSingleAttachment"),
                              ("ignoreParent", "bIgnoreParentEncroachmentCheck"),
                              ("skipEncroachment", "bAttachToDisableEncroachmentCheck"),
                              ("noGround", "bSnapForceNoGroundRequirement"),
                              ("noLink", "bInvalidForStructureLinking"),
                              ("forceLink", "bForceStructureLinking"),
                              ("alternateTrace", "bSnapToUseAlternatePlacemenTraceScale"),
                              ("override", "bUseBPOverrideAllowSnapPoint")]:
                if f(prop, "Bool"):
                    pt[key] = True
            compare = f("PointComparisonExtraRotOffset", "Struct")
            if compare and any(compare):
                pt["compareRot"] = compare
            points.append(pt)
        return points


def metadata(b, key):
    match = re.search(b"\0\0\0" + key.encode() + rb"\x00....[^\x00']*'([^\x00']+)'", b, re.S)
    return match.group(1).decode() if match else ""


def meshes(asset):
    paths = [asset.object_ref(i).split(".")[0] for i,(kind,name,outer) in asset.imports.items()
             if kind == "StaticMesh" and outer in asset.imports and not name.startswith("CM_")]
    m = asset.parse("StaticMesh", "Object")
    if m and m.split(".")[0] in paths:
        paths.insert(0, m.split(".")[0])
    return list(dict.fromkeys(paths))


def translations(root):
    """Read the public display names from DevKit's own Chinese PO file."""
    po = root / "Localization/ShooterGame/zh/ShooterGame.po"
    if not po.is_file():
        return {}
    reg = r'^#: (/Game/[^\n]+)\.\.DescriptiveName(?:Base)?\nmsgctxt [^\n]*\nmsgid "([^\n]*)"\nmsgstr "([^\n]*)"'
    return {pkg: tr for pkg,src,tr in re.findall(reg, po.read_text("utf-8-sig"), re.M) if tr}


def localized_names(tr, structure, v):
    """Use structure labels first. Disambiguate variants sharing one inventory item."""
    item = v["item"].split(".")[0]
    tag = v["tag"]
    cls = structure.split(".")[0]
    name = cls.rsplit("/", 1)[1]
    item_zh = tr.get(item, "")
    zh = tr.get(cls, "") or item_zh
    material = next((cn for en, cn in (
        ("Greenhouse","温室"),("Tek","泰克"),("Metal","金属"),("Wood","木制"),
        ("Stone","石制"),("Thatch","茅草"),("Adobe","黏土"))
        if en.lower() in item.rsplit("/",1)[-1].lower()), "")
    if name == "StructureBP_Wall_Scaffolding":
        material, zh = "木制", "木制脚手架墙"
    elif "Door_Secret" in name:
        zh = material + "暗门"
    elif tag.startswith(("Railing", "Wall_Sloped", "Ramp_Corner", "Roof_Corner", "Stairs_Spiral")):
        side = ("左" if "_Left" in tag else "右" if "_Right" in tag else "")
        inverse = "倒置" if "_Inverted" in tag else ""
        if tag.startswith("Railing"):
            style = "缓斜" if "Shallow" in tag else "斜" if "Sloped" in tag else ""
            part = ("半截" if "Half" in tag else "") + style + "栏杆"
        elif tag.startswith("Wall"):
            part = "矮斜墙" if "Shallow" in tag else "斜墙"
        elif tag.startswith("Ramp"):
            part = "直角三角斜坡"
        elif tag.startswith("Roof"):
            part = "直角三角屋顶"
        else:
            part = "螺旋楼梯"
        zh = material + part + ("（" + side + inverse + "）" if side or inverse else "")
    elif tag in ("Floor_Quarter", "Floor_Thin_Quarter", "Floor_Thin_Square", "Floor_Thin_Triangle",
                 "Roof_Tri_Inverted", "Roof_Triangle", "Ceiling_Door_Double", "Door_Single", "Door_Window"):
        zh = material + {
            "Floor_Quarter":"小地基", "Floor_Thin_Quarter":"薄小地基", "Floor_Thin_Square":"薄地基",
            "Floor_Thin_Triangle":"薄三角地基", "Roof_Tri_Inverted":"三角屋顶（倒置）",
            "Roof_Triangle":"三角屋顶", "Ceiling_Door_Double":"双开天窗门",
            "Door_Single":"单开门", "Door_Window":"窗门",
        }[tag]
    elif tag in ("Sign_Large","Sign_Wall"):
        zh = material + ("大型标识板" if tag == "Sign_Large" else "壁挂标识板")
    elif tag == "Gravestone" or name == "StructureBP_Gravestone_HW":
        zh = "墓碑"
    elif tag == "Ladder":
        zh = material + "梯子"
    elif tag == "Pillar_Flat_Thin":
        zh = material + "细梁"
    elif "&" in zh or "," in zh:
        part = {"Bookshelf":"书架", "Ceiling_Square":"天花板", "Floor_Triangle":"三角地基",
                "Ceiling_Quarter":"小天花板", "Ceiling_Doorway":"天窗框", "Wall_Doorway":"门框",
                "Roof":"屋顶", "Ramp":"斜坡", "Wall":"墙", "Wall_Window":"窗框墙",
                "Fence_Foundation":"栅栏地基"}.get(tag)
        if part:
            zh = material + part
    if not zh:
        zh = {"AlarmTrap":"警报陷阱","C4Charge":"C4 炸药","C4Tripwire":"绊线炸药",
              "PoisonTrap":"毒气陷阱","SleepingBag":"睡袋","StorageBox_ChristmasGift":"圣诞礼盒",
              "StructureBase_LightString":"灯串","StructureBase_DecorBox":"装饰箱"}.get(name, "")
    if not zh and "Pumpkin" in name:
        zh = "南瓜装饰" + {"Clump":"（成组）","Large":"（大）","Medium":"（中）",
                           "Small":"（小）","Standing":"（直立）"}.get(name.split("_")[-1],"")
    return {"zh": zh or name, "itemZh": item_zh or tr.get(cls, "") or zh or name,
            "material": material}


class Library:
    def __init__(self, root):
        self.root = root
        self.classes = {}
        self.bases = {}
        self.snapsets = {}
        self.rule_definitions = {}
        self.cdo_count = 0
        self.errors = []

    def resolve(self, class_path):
        package = class_path.split(".")[0]
        if package in self.bases:
            return self.bases[package]
        self.bases[package] = {}
        if not package.startswith("/Game/"):
            return {}
        b = path_to_asset(self.root, package).read_bytes()
        base = metadata(b, "ParentClass")
        item = self.resolve(base).copy() if base else {}
        item["base"] = base
        asset = Asset(b)
        if not asset.cdo:
            raise ValueError("No class default object")
        self.cdo_count += 1
        item["ancestry"] = [base] + item.get("ancestry", []) if base else []
        rules = asset.placement_rules()
        if rules:
            self.rule_definitions[class_path] = rules
        item["rules"] = {**item.get("rules", {}), **rules}
        for key, prop, kind in [
            ("item", "ConsumesPrimalItem", "Object"), ("tag", "StructureTag", "Name"),
            ("flags", "StructureSnapTypeFlags", "Int"), ("extra", "ExtraStructureSnapTypeFlags", "Struct"),
            ("requiresSnap", "bRequiresSnapping", "Bool"), ("flippable", "bIsFlippable", "Bool"),
            ("rotate", "bAllowSnapRotation", "Bool"), ("rotateTags", "AllowSnapRotationForTags", "Array"),
        ]:
            val = asset.parse(prop, kind, *asset.cdo)
            if val is not None:
                item[key] = val
        paths = meshes(asset)
        if paths:
            item["mesh"] = paths[0]
        # Several devices and turrets use a skeletal component for their visible
        # geometry. Never identify a collision primitive or projectile as that mesh.
        skeletal = [asset.object_ref(i).split(".")[0] for i,(kind,name,outer) in asset.imports.items()
                    if kind == "SkeletalMesh" and outer in asset.imports]
        if skeletal:
            item["skeletalMesh"] = skeletal[0]
        if item.get("mesh", "").split("/")[-1] in {
            "Cube","CubeSimpleCollision","SM_Crate_Wooden_Big","SM_Sphere","rocket","SM_drumstick"
        }:
            item["mesh"] = next((m for m in paths if m.endswith(("/SM_DedicatedStorage_Full","/SM_Drums"))), "")
        try:
            points = asset.snap_points()
        except Exception as exc:
            self.errors.append((package, repr(exc)))
            item.pop("snaps", None)
        else:
            if points is not None:
                self.snapsets[package] = points
                item["snaps"] = package
        self.bases[package] = item
        return item

    def add(self, class_path, required=False):
        if class_path in self.classes:
            return
        try:
            item = self.resolve(class_path)
            if not required and not item.get("item"):
                return
            self.classes[class_path] = {"item": "", "base": "", "mesh": "", "snaps": "",
                                        "flags": 0, "extra": [0,0,0], "tag": "None", **item}
        except Exception as exc:
            self.errors.append((class_path, repr(exc)))

    def scan(self):
        paths = ["PrimalEarth/Structures", "PrimalEarth/StructuresPlus",
                 "PrimalEarth/CoreBlueprints/Items/Structures/Roofs", "ScorchedEarth/Structures/Adobe"]
        for path in paths:
            for file in sorted((self.root / path).rglob("*.uasset")):
                if re.match(r"(?i)^(?:GC_|M_|MI_|T_|FX_|PS_|Icons?|HUD_|PrimalItem|EngramEntry|StructureSettings)", file.stem):
                    continue
                if re.search(r"(?i)/(?:Models?|Materials?|Textures?|Icons?|Skins|Emitters|Templates|ArtifactCrates|GeometryCollections)/", file.as_posix()):
                    continue
                if file.stat().st_size > 4_000_000:
                    continue
                b = file.read_bytes()
                # These two door children inherit their inventory item from Door_Tek_Base.
                if b"ConsumesPrimalItem\0" not in b and file.stem not in ("Door_Tek", "Window_Tek"):
                    continue
                if not re.search(r"(?i)Structure|PrimalDoor", metadata(b, "NativeParentClass")):
                    continue
                self.add(classpath("/Game/" + file.relative_to(self.root).with_suffix("").as_posix()))

    def write(self, path):
        tr = translations(self.root)
        for k, item in self.classes.items():
            item.update(localized_names(tr, k, item))
        keys = sorted({c["snaps"] for c in self.classes.values() if c["snaps"]})
        snapsets = {k: self.snapsets[k] for k in keys}
        obj = {"classes": dict(sorted(self.classes.items())), "snaps": snapsets,
               "ruleDefs": dict(sorted(self.rule_definitions.items())),
               "ruleStats": {"packageCDOs": self.cdo_count,
                             "columns": sum(len(group) for group in PLACEMENT_FIELDS.values())}}
        path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",",":"), allow_nan=False), encoding="utf-8")
        print("Classes", len(self.classes), "snap sets", len(keys), "snap points", sum(map(len, snapsets.values())))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    p.add_argument("--templates", type=Path, default=HERE.parent)
    p.add_argument("--out", type=Path, default=HERE / "catalog.json")
    p.add_argument("--templates-only", action="store_true")
    args = p.parse_args()
    sources = {e["structure"] for file in args.templates.glob("template-*.json")
               for e in json.loads(file.read_bytes())["entries"]}
    lib = Library(args.root)
    for s in sorted(sources):
        lib.add(s, required=True)
    if not args.templates_only:
        lib.scan()
        # Additional class references found in the installed Default/Featured template data.
        for s in json.loads((HERE/'bundled-classes.json').read_text('utf8')):
            lib.add(s, required=True)
    lib.write(args.out)
    for field in ["item", "base", "mesh", "snaps", "flags"]:
        missing = [s.split(".")[1] for s in sorted(sources) if not lib.classes.get(s, {}).get(field)]
        print(f"Missing {field} in samples {len(missing)}/{len(sources)}", ", ".join(missing[:15]))
    for src, err in lib.errors:
        print("ERROR", src, err, file=sys.stderr)


if __name__ == "__main__":
    main()
