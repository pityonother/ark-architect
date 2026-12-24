"""Compile the workshop's local design studies to an in-memory Atelier extension.

Offline: python -B work/devkit/cq_atelier.py
Editor: with providers mounted and work/devkit on sys.path, call
state = install(folder), design = convert(template, state), then restore(state)
before ending the dedicated lab. Never compile or save the asset or map.
The emitted IDs are editor-local, not game inventory cosmetics.
"""

from collections import Counter, defaultdict
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path

SKIN = "/ArchitectAtelier/Structure_Atelier.Structure_Atelier_C"
SLOT, CID = 2, 7301
PROXY = "/Game/PrimalEarth/Test/StructureSkinCustomBP.StructureSkinCustomBP_C"
PROVIDERS = {
    "DollhouseDeluxe",
    "ElvenStructureSkins",
    "OrientalSanctum",
    "Skins_ModernPlaster",
    "ArkitectsParadise",
    "Trees",
    "ZSJZ_skin",
    "FACTORYHANGAR",
    "Vines",
}


def _read(path):
    return json.loads(Path(path).read_bytes())


def _save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(data, ensure_ascii=False, allow_nan=False, indent=1),
        encoding="utf-8",
    )
    tmp.replace(path)


def _vec(obj, fields="XYZ"):
    return [float(obj[k]) for k in fields]


def _angles(obj):
    return _vec(obj, ("Pitch", "Yaw", "Roll"))


def _matrix(angles):
    p, y, r = map(math.radians, angles)
    sp, sy, sr = map(math.sin, (p, y, r))
    cp, cy, cr = map(math.cos, (p, y, r))
    return [
        [cp * cy, sr * sp * cy - cr * sy, -cr * sp * cy - sr * sy],
        [cp * sy, sr * sp * sy + cr * cy, cy * sr - cr * sp * sy],
        [sp, -sr * cp, cr * cp],
    ]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _orientation(m):
    # UE uses a left-handed Pitch/Yaw/Roll. Handle the vertical forward axis.
    py = math.hypot(m[0][0], m[1][0])
    p = math.atan2(m[2][0], py)
    y = math.atan2(m[1][0], m[0][0]) if py > 1e-8 else math.atan2(-m[0][1], m[1][1])
    r = math.atan2(-m[2][1], m[2][2]) if py > 1e-8 else 0
    out = [math.degrees(a) for a in (p, y, r)]
    if any(abs(x - y) > 1e-6 for a, b in zip(m, _matrix(out)) for x, y in zip(a, b)):
        raise ValueError("component orientation")
    return out


def _ref(ref):
    if "AssetPathName" in ref:
        name = ref["AssetPathName"]
    else:
        obj = ref["ObjectPath"].rsplit(".", 1)[0]
        name = obj + "." + obj.rsplit("/", 1)[1]
    if (
        not name.startswith("/")
        or name.split("/")[1] not in PROVIDERS | {"Game"}
        or any(c in name for c in "\"'\\\n\r")
        or ".." in name
    ):
        raise ValueError(name)
    return name


def _params(m, warnings):
    out = {}
    for kind in ("FloatParams", "ColorParams", "TextureParams"):
        for d in m.get(kind, ()):
            name, raw = d["Key"], d["Value"]
            if name in ("", "None"):
                warnings.add("source-empty-parameter-name")
                continue
            if any(x in name for x in "\"'\\\r\n"):
                raise ValueError(name)
            if kind == "FloatParams":
                value = float(raw)
            elif kind == "ColorParams":
                value = _vec(raw, "RGBA")
            else:
                value = _ref(raw)
            out.setdefault(kind, {})[name] = value
    return out


def _recipe(row, reg, tag, n, flags):
    props = reg["props"]
    if (
        reg["plugin"] == "Trees"
        and props.get("SkinVariants")
        and not props.get("SkinData")
    ):
        if n < 1:
            raise ValueError("Trees base skin")
        choice = props["SkinVariants"][n - 1]
    else:
        (root,) = (
            v for v in props["SkinData"] if v["Tag"].casefold() == tag.casefold()
        )
        if row.get("zeroBased"):
            choice = root["Variants"][n]
        elif n:
            choice = root["Variants"][n - 1]
        else:
            if root["bUseMeshForPreviewOnly"]:
                raise ValueError(("preview only", tag))
            choice = root
    # Bake BSE around the source instance pivot. The unified base performs
    # DecorBoxCorrector itself. A second -90 degree rotation would be wrong.
    rootloc = _vec(choice["RootLoc"])
    rootrot = _angles(choice["RootRot"])
    scale, flip = 1.0, [1, 1, 1]
    warnings, opacity = set(), None
    for f in flags:
        if f.startswith("BSE^"):
            fields = [float(x) for x in f[4:].split("|")]
            if len(fields) not in (4, 7) or any(fields[:3]):
                raise ValueError(("unobserved BSE", f))
            lo, hi = row.get("extents", (0.0001, 1000))
            scale = min(hi, max(lo, fields[3] or 1.0))
            if len(fields) == 7:
                flip = [-1 if x > 0 else 1 for x in fields[4:]]
                if math.prod(flip) < 0:
                    raise ValueError(("single-axis reflection", f))
        elif row["id"] == 1062233 and row["cid"] == 210 and f == "-0.5":
            opacity = max(0.0, min(1.0, row["opacity"] + float(f)))
            warnings.add("glass-opacity-estimated")
        elif row["id"] == 1176885 and f in ("|hyperrocks|T|||", "11768850"):
            warnings.add("provider-script-not-run")
        else:
            raise ValueError(("unexpected source parameter", f))
    basis = [[x * s for x, s in zip(line, flip)] for line in _matrix(rootrot)]
    parts = []
    for c in choice.get("Components", [choice] + choice.get("ExtraComponents", [])):
        rot = _angles(c["MeshRot"])
        pos = _vec(c["MeshLoc"])
        loc = [v + scale * _dot(line, pos) for v, line in zip(rootloc, basis)]
        if any(rootrot) or -1 in flip:
            rot = _orientation(
                [[_dot(line, col) for col in zip(*_matrix(rot))] for line in basis]
            )
        mesh = _ref(c.get("StaticMesh") or c["Mesh"])
        materials, params = [], {}
        for slot, m in enumerate(c["MaterialOverrides"]):
            mat = _ref(m["MaterialOverride"]) if m["MaterialOverride"] else None
            materials.append(mat)
            opts = _params(m, warnings)
            if opacity is not None and mat and "ClearGlass" in mat:
                opts.setdefault("FloatParams", {})["Opacity"] = opacity
            if opts:
                params[str(slot)] = opts
        part = dict(
            mesh=mesh,
            loc=loc,
            rot=rot,
            scale=[v * scale for v in _vec(c["MeshScale"])],
            materials=materials,
            params=params,
        )
        for fx in c.get("ParticleSystems", ()):
            part.setdefault("particles", []).append(
                dict(
                    path=_ref(fx["ParticleSystem"]),
                    loc=_vec(fx["Loc"]),
                    rot=_angles(fx["Rot"]),
                    scale=_vec(fx["Scale"]),
                    params=_params(fx, warnings),
                )
            )
            warnings.add("particle-visibility-unverified")
        parts.append(part)
    if not parts:
        raise ValueError(("missing components", tag, n))
    return parts, sorted(warnings)


def _key(e, tags):
    data = e["skinData"]
    if any(data[k] for k in ("objectParams", "floatParams", "nameParams")):
        raise ValueError("unexpected payload")
    vrt = [int(s[4:]) for s in data["stringParams"] if s.startswith("VRT^")]
    if len(vrt) > 1:
        raise ValueError("multiple variant indices")
    flags = tuple(sorted(s for s in data["stringParams"] if not s.startswith("VRT^")))
    return (
        e["skinId"],
        e["skinVariant"],
        tags[e["structure"]],
        vrt[0] if vrt else 0,
        flags,
    )


def _lookup(theme):
    return {
        (d["mod"], d["cid"], d["tag"], d["n"], tuple(d["flags"])): d
        for d in theme["options"]
    }


def number(e, state):
    if not e["skinId"]:
        return 0
    k = _key(e, state["theme"]["tags"])
    d = state["lookup"][k]
    if e["skin"] not in (d["source"], PROXY):
        raise ValueError(e["skin"])
    return state["bases"].get(k[2], 0) + d["offset"]


def convert(template, state):
    out = deepcopy(template)
    for e in out["entries"]:
        n = number(e, state)
        if n:
            e.update(skin=SKIN, skinId=SLOT, skinVariant=CID)
            e["skinData"]["stringParams"] = ["VRT^" + str(n)]
    return out


def _verify_part_transforms(option, look, shapes):
    # Read the workbench's pre-existing 3 x 4 local transforms independently.
    # BSE is applied by its viewer at render time, after selecting the look.
    if len(look["parts"]) != len(option["parts"]):
        raise ValueError("workshop and provider component counts differ")
    axes = _matrix((-90, 0, 0) if option["tag"].startswith("DecorBox_") else (0, 0, 0))
    scale, signs = 1.0, [1, 1, 1]
    for field in option["flags"]:
        if field.startswith("BSE^"):
            raw = list(map(float, field[4:].split("|")))
            scale = raw[3] or 1.0
            if len(raw) == 7:
                signs = [-1 if f > 0 else 1 for f in raw[4:]]
    errors = []
    for part, (key, matrix, _) in zip(option["parts"], look["parts"]):
        if shapes[part["mesh"].split(".")[0]]["key"] != key:
            raise ValueError(("source mesh differs", part["mesh"]))
        local = _matrix(part["rot"])
        for k in range(4):
            col = [matrix[k + 4 * j] for j in range(3)]
            root = [
                _dot(row, col) * sign * scale for row, sign in zip(zip(*axes), signs)
            ]
            out = part["loc"] if k == 3 else [r[k] * part["scale"][k] for r in local]
            errors.extend(abs(_dot(row, root) - _dot(row, out)) for row in axes)
    if not all(x < 1e-5 for x in errors):
        raise ValueError(("workshop transform differs", option["tag"], max(errors)))
    return max(errors)


def prepare(folder=None):
    work = Path(__file__).resolve().parents[1]
    folder = Path(folder) if folder else work / "output/cq-pie/atelier"
    src = work.parent / "local-data/collections/changqing-design"
    idx = work / "output/skins/index"
    db = (
        _read(work / "snap/catalog.json")["classes"]
        | _read(idx.parent / "snap/catalog.json")["classes"]
    )
    catalog = _read(idx / "all-catalog.json")
    shapes = _read(idx / "all-shapes.json")
    max_error = 0.0
    regs = {(d["id"], d["cid"]): d for d in _read(idx / "registrations.json")}
    by_id = {(s["id"], s["cid"]): i for i, s in enumerate(catalog["sets"])}
    looks = {
        (x["s"], x["tag"].casefold(), n): x
        for x in catalog["looks"]
        for n in [x["n"], *x.get("aliases", [])]
    }
    tags, uses, options, plugins = {}, Counter(), [], {}
    inputs, templates = [], []
    for r in _read(src / "index.json")["items"]:
        raw = (src / (r["native"] + ".json")).read_bytes()
        if hashlib.sha256(raw).hexdigest() != r["hash"]:
            raise ValueError("Unexpected design input")
        t = json.loads(raw)
        templates.append(t)
        inputs.append(r["native"])
        for e in t["entries"]:
            if e["skinId"]:
                tags[e["structure"]] = db[e["structure"]]["tag"]
                uses[_key(e, tags)] += 1
    counts = Counter()
    for key, hits in sorted(uses.items()):
        mod, cid, tag, n, flags = key
        ix = by_id[mod, cid]
        row, reg = catalog["sets"][ix], regs[mod, cid]
        if row["version"] != reg["version"] or reg["plugin"] not in PROVIDERS:
            raise ValueError(row)
        plugins[reg["plugin"]] = [mod, reg["version"]]
        parts, warnings = _recipe(row, reg, tag, n, flags)
        look = looks[ix, tag.casefold(), n]
        if look.get("partial"):
            warnings.append("catalog-preview-partial")
        counts[tag] += 1
        options.append(
            dict(
                mod=mod,
                cid=cid,
                tag=tag,
                n=n,
                flags=flags,
                hits=hits,
                source=reg["skin"],
                offset=counts[tag],
                parts=parts,
                warnings=warnings,
            )
        )
        max_error = max(max_error, _verify_part_transforms(options[-1], look, shapes))
    theme = dict(tags=tags, options=options, plugins=plugins, inputs=inputs)
    if set(plugins) != PROVIDERS:
        raise ValueError("unexpected package set")
    basemap = _read(work / "output/unified/rose1/saved-audit.json")["audit"]["variants"]
    state = dict(lookup=_lookup(theme), theme=theme, bases=basemap)
    stats = []
    for i, t in enumerate(templates, 1):
        unified = convert(t, state)
        changed = Counter()
        for j, (e, u) in enumerate(zip(t["entries"], unified["entries"])):
            if e == u:
                assert not e["skinId"]
                continue
            key = _key(e, tags)
            idx = int(u["skinData"]["stringParams"][0][4:])
            assert state["lookup"][key]["offset"] == idx - basemap.get(key[2], 0)
            assert all(
                e[k] == u[k]
                for k in e
                if k not in {"skin", "skinId", "skinVariant", "skinData"}
            )
            changed["skins"] += 1
            changed["bse"] += int(any(v.startswith("BSE^") for v in key[4]))
            for flag in state["lookup"][key]["warnings"]:
                changed[flag] += 1
        stats.append(dict(index=i, name=t["name"], total=len(t["entries"]), **changed))
    totals = dict(
        total=sum(r["total"] for r in stats),
        skins=sum(uses.values()),
        bse=sum(r.get("bse", 0) for r in stats),
        tags=len(counts),
        classes=len(tags),
        packages=len(plugins),
        options=len(options),
        components=sum(len(d["parts"]) for d in options),
    )
    if (totals["total"], totals["skins"], totals["bse"]) != (17994, 17960, 157):
        raise ValueError(totals)
    _save(folder / "theme.json", theme)
    _save(
        folder / "plan.json",
        dict(
            totals=totals,
            stats=stats,
            added=counts,
            expectedPrefix=basemap,
            maxComponentMatrixError=max_error,
        ),
    )
    print(totals)
    return theme


def offline(folder):
    folder = Path(folder)
    theme = _read(folder / "theme.json")
    return dict(
        theme=theme,
        lookup=_lookup(theme),
        bases=_read(folder / "plan.json")["expectedPrefix"],
    )


def _prop(cdo, key, value, u):
    # Avoid edit notifications, Blueprint reinstancing and transaction writes.
    mode = getattr(getattr(u, "PropertyAccessChangeNotifyMode", None), "NEVER", None)
    if mode is not None:
        try:
            cdo.set_editor_property(key, value, notify_mode=mode)
            return
        except TypeError:
            pass
    cdo.set_editor_property(key, value)


def _clone(row, u):
    if hasattr(row, "copy"):
        return row.copy()
    new = u.PrimalStructureSkinData()
    new.import_text(row.export_text())
    return new


def _counts(cdo):
    return {str(r.tag): len(r.variants) for r in cdo.get_editor_property("SkinData")}


def install(folder, *, check_meshes=False):
    """Append this run's variants to the loaded Atelier defaults, without saving.

    Register all provider mount points before calling this. Keep the returned
    state alive in the editor process (not serialized across the RPC boundary).
    Optional mesh preflight reads the static mesh objects as well as materials.
    """
    import unreal as u
    import atelier_assets as aa

    state = offline(folder)
    asset = u.load_class(None, SKIN)
    if not asset or asset.get_path_name() != SKIN:
        raise RuntimeError("Atelier content plugin not ready")
    cdo = u.get_default_object(asset)
    key = "StructureSkinSupportedStructures"
    targets = list(cdo.get_editor_property(key))
    original = [_clone(v, u) for v in cdo.get_editor_property("SkinData")]
    texts = [r.export_text() for r in original]
    if any("CQAtelier-" in s for s in texts):
        raise RuntimeError("CQ Atelier is already installed for this editor process")
    existing = {str(row.tag).casefold(): row for row in original}
    bases = {str(r.tag): len(r.variants) for r in original}
    expected = state["bases"]
    if bases != expected:
        raise ValueError(("unexpected existing theme slots", bases, expected))
    classes = {v.get_path_name(): v for v in targets}
    for path in sorted(state["theme"]["tags"]):
        if path not in classes:
            cls = u.load_class(None, path)
            if not cls:
                raise ValueError(("missing structure class", path))
            classes[path] = cls
    spec = defaultdict(list)
    wall_roots = []
    assets = set()
    for option in state["theme"]["options"]:
        tag = option["tag"]
        if option["offset"] != len(spec[tag]) + 1:
            raise ValueError(("invalid atelier ordinal", option))
        label = f"CQAtelier-{option['mod']}-{option['cid']}-{option['n']}-{option['offset']}"
        parts = option["parts"]
        if (
            tag == "Wall_Large"
            and option["mod"] == 1376200
            and option["cid"] in (3, 5)
            and option["n"] == 0
            and parts[0]["mesh"].endswith("/Wall_Stone_2.Wall_Stone_2")
        ):
            # The four-wall construction overwrites each MeshLoc. Use the
            # single-wall pivot once at the variant root, before replication.
            assert len(parts) == 1 and parts[0]["loc"] == [0, 0, -300]
            parts = deepcopy(parts)
            parts[0]["loc"] = [0, 0, 0]
            wall_roots.append(label)
        spec[tag].append((label, parts))
        for part in option["parts"]:
            assets.add(part["mesh"])
    # IoStore may keep a different spelling for an object's FName and
    # its package. Require an actual mounted reference, never substitute
    # another object's path. Use the exact UE spelling for both the CDO
    # and the per-actor verification plan, preserving the source on disk.
    cache = {}

    def resolve(path):
        if path not in cache:
            obj = u.load_object(None, path)
            if not obj:
                raise RuntimeError(("unavailable mounted asset", path))
            new = obj.get_path_name()
            if path.casefold() != new.casefold():
                raise RuntimeError(("unexpected redirected asset", path, new))
            cache[path] = new
        return cache[path]

    for option in state["theme"]["options"]:
        for part in option["parts"]:
            if check_meshes:
                part["mesh"] = resolve(part["mesh"])
            part["materials"] = [resolve(m) if m else None for m in part["materials"]]
            for params in part["params"].values():
                tex = params.get("TextureParams", {})
                for name, path in tex.items():
                    tex[name] = resolve(path)
            for effect in part.get("particles", []):
                effect["path"] = resolve(effect["path"])
    state["canonical"] = {k: v for k, v in cache.items() if k != v}
    # The existing Atelier authoring helper only builds detached structs here.
    # Its compile and save operations are not used.
    additions = aa.build_data(spec)
    if wall_roots:
        row = next(r for r in additions if str(r.tag) == "Wall_Large")
        raw = row.export_text()
        for label in wall_roots:
            token = 'Name="' + label + '"'
            assert raw.count(token) == 1
            raw = raw.replace(token, token + ",RootLoc=(X=0,Y=0,Z=-150)")
        row.import_text(raw)
        for v in row.variants:
            if str(v.name) in wall_roots:
                assert v.root_loc.z == -150
    merged = {str(row.tag).casefold(): _clone(row, u) for row in original}
    for new in additions:
        name = str(new.tag).casefold()
        if name in existing:
            old = merged[name]
            prefix = [v.export_text() for v in old.variants]
            # Variants is EditDefaultsOnly on 5.8. Import a detached copy with
            # the appended list, leaving the existing editor asset untouched.
            before, sep, rest = old.export_text().rpartition("),SoundOverrides=")
            assert sep and "Variants=(" in before and prefix
            old = u.PrimalStructureSkinData()
            old.import_text(
                before
                + ","
                + ",".join(v.export_text() for v in new.variants)
                + sep
                + rest
            )
            merged[name] = old
            if prefix != [v.export_text() for v in old.variants][: len(prefix)]:
                raise RuntimeError(("prefix changed", name))
        else:
            merged[name] = new
    requested = {str(r.tag): len(r.variants) for r in merged.values()}
    n = sum(requested.values()) - sum(bases.values())
    if n != len(state["theme"]["options"]):
        raise ValueError(("slot count", n))
    state.update(
        cdo=cdo,
        original=original,
        texts=texts,
        targets=targets,
        bases=bases,
        active=True,
    )
    try:
        _prop(cdo, key, list(classes.values()), u)
        _prop(cdo, "SkinData", list(merged.values()), u)
        if _counts(cdo) != requested:
            raise RuntimeError("Atelier CDO readback mismatch")
        for row in cdo.get_editor_property("SkinData"):
            tag = str(row.tag)
            if tag in spec:
                labels = [str(v.name) for v in row.variants][bases.get(tag, 0) :]
                if labels != [v[0] for v in spec[tag]]:
                    raise RuntimeError(("Atelier labels mismatch", tag))
        if len(cdo.get_editor_property(key)) != len(classes):
            raise RuntimeError("Atelier targets readback mismatch")
    except Exception:
        restore(state)
        raise
    state["summary"] = dict(
        tags=len(spec),
        added=n,
        prefix=sum(bases.values()),
        total=sum(requested.values()),
        targets=len(classes),
        meshPaths=len(assets),
        checkedMeshes=check_meshes,
        canonicalized=len(state["canonical"]),
    )
    return state


def restore(state):
    """Restore prior values exactly while the laboratory process still exists."""
    import unreal as u

    if not state.get("active"):
        return False
    cdo = state["cdo"]
    key = "StructureSkinSupportedStructures"
    _prop(cdo, "SkinData", state["original"], u)
    _prop(cdo, key, state["targets"], u)
    if [r.export_text() for r in cdo.get_editor_property("SkinData")] != state[
        "texts"
    ] or list(cdo.get_editor_property(key)) != state["targets"]:
        raise RuntimeError("Original Atelier CDO values did not round-trip")
    state["active"] = False
    return True


if __name__ == "__main__":
    prepare()
