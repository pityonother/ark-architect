"""White Ray: local Atelier theme with native, per-entry scale parameters.

python -B work/devkit/manta_theme.py
In the disposable editor after mounting the providers, hold state=install()
until the trial finishes, then restore(state). Never save or compile defaults.
"""

from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
import math
from pathlib import Path

import cq_atelier as at

WORK = Path(__file__).resolve().parents[1]
BASE = WORK / "output/manta-pie"
SOURCE = WORK / "output/manta/manta.json"


def _key(entry, tags):
    mod, cid, tag, n, flags = at._key(entry, tags)
    if len(flags) > 1 or any(not s.startswith("BSE^0|0|0|") for s in flags):
        raise ValueError(("unexpected White Ray parameters", flags))
    # Every occurrence of the same look shares one variant. BSE stays in the
    # original construction entry. MeshScale/MeshLoc must not include it.
    return mod, cid, tag, n, ()


def number(entry, state):
    key = _key(entry, state["theme"]["tags"])
    option = state["lookup"][key]
    if entry["skin"] not in (option["source"], at.PROXY):
        raise ValueError(entry["skin"])
    return state["bases"].get(key[2], 0) + option["offset"]


def convert(template, state):
    out = deepcopy(template)
    for src, dst in zip(template["entries"], out["entries"], strict=True):
        vrt = number(src, state)
        dst.update(skin=at.SKIN, skinId=at.SLOT, skinVariant=at.CID)
        dst["skinData"]["stringParams"] = [f"VRT^{vrt}"] + [
            s for s in src["skinData"]["stringParams"] if not s.startswith("VRT^")
        ]
    return out


def prepare(folder=BASE, *, source=SOURCE):
    folder = Path(folder)
    idx = WORK / "output/skins/index"
    db = (
        at._read(WORK / "snap/catalog.json")["classes"]
        | at._read(idx.parent / "snap/catalog.json")["classes"]
    )
    catalog = at._read(idx / "all-catalog.json")
    shapes = at._read(idx / "all-shapes.json")
    regs = {(r["id"], r["cid"]): r for r in at._read(idx / "registrations.json")}
    by_id = {(s["id"], s["cid"]): i for i, s in enumerate(catalog["sets"])}
    looks = {
        (x["s"], x["tag"].casefold(), n): x
        for x in catalog["looks"]
        for n in [x["n"], *x.get("aliases", [])]
    }
    raw = source.read_bytes()
    t = json.loads(raw)
    tags = {e["structure"]: db[e["structure"]]["tag"] for e in t["entries"]}
    uses = Counter(_key(e, tags) for e in t["entries"])
    counts, options, plugins = Counter(), [], {}
    max_error = 0
    for (mod, cid, tag, n, flags), hits in sorted(uses.items()):
        ix = by_id[mod, cid]
        row, reg = catalog["sets"][ix], regs[mod, cid]
        if row["version"] != reg["version"] or reg["plugin"] not in at.PROVIDERS:
            raise ValueError(row)
        plugins[reg["plugin"]] = [mod, reg["version"]]
        parts, warnings = at._recipe(row, reg, tag, n, flags)
        look = looks[ix, tag.casefold(), n]
        if look.get("partial"):
            raise ValueError(("missing components", tag, n))
        counts[tag] += 1
        option = dict(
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
        max_error = max(max_error, at._verify_part_transforms(option, look, shapes))
        options.append(option)
    theme = dict(tags=tags, options=options, plugins=plugins, inputs=[source.name])
    prefix = at._read(WORK / "output/unified/rose1/saved-audit.json")["audit"][
        "variants"
    ]
    state = dict(theme=theme, bases=prefix, lookup=at._lookup(theme))
    unified = convert(t, state)
    scales, limits, boxes = [], [], 0
    reverse = {
        (opt["tag"], prefix.get(opt["tag"], 0) + opt["offset"]): opt for opt in options
    }
    for src, dst in zip(t["entries"], unified["entries"], strict=True):
        mod, cid, tag, n, flags = at._key(src, tags)
        _, _, _, vrt, current = at._key(dst, tags)
        opt = reverse[tag, vrt]
        if (opt["mod"], opt["cid"], opt["n"], current) != (mod, cid, n, flags):
            raise ValueError("unified skin mapping")
        if any(
            src[k] != dst[k]
            for k in src.keys() - {"skin", "skinId", "skinVariant", "skinData"}
        ):
            raise ValueError("changed structure data")
        if flags:
            row = catalog["sets"][by_id[mod, cid]]
            value = float(flags[0].split("|")[-1])
            lo, hi = row["extents"]
            if not row.get("scale") or not lo <= value <= hi:
                raise ValueError(("provider scale range", tag, value))
            limits.append((lo, hi))
            scales.append(value)
            boxes += int(tag.startswith("DecorBox_"))
    # Only expose the range supported by every source used for scaling.
    extents = [max(x[0] for x in limits), min(x[1] for x in limits)]
    if not extents[0] <= min(scales) <= max(scales) <= extents[1]:
        raise ValueError("disjoint scale ranges")
    totals = dict(
        total=len(t["entries"]),
        options=len(options),
        components=sum(len(o["parts"]) for o in options),
        bse=len(scales),
        boxesBse=boxes,
        structureBse=len(scales) - boxes,
        minScale=min(scales),
        maxScale=max(scales),
    )
    if source == SOURCE and (totals["total"], totals["bse"], boxes) != (1982, 1236, 148):
        raise ValueError(totals)
    at._save(folder / "theme.json", theme)
    at._save(folder / "unified.json", unified)
    at._save(
        folder / "plan.json",
        dict(
            totals=totals,
            expectedPrefix=prefix,
            added=counts,
            originalSha256=sha256(raw).hexdigest(),
            nativeScale=True,
            extents=extents,
            maxComponentMatrixError=max_error,
        ),
    )
    print(totals, plugins, extents, max_error)


def install(folder=BASE, *, check_meshes=True, source=SOURCE):
    """Use the standard skin parent with scaling enabled only on this theme."""
    import unreal as u

    folder = Path(folder)
    plan = at._read(folder / "plan.json")
    if (
        not plan["nativeScale"]
        or plan["originalSha256"] != sha256(source.read_bytes()).hexdigest()
    ):
        raise ValueError("White Ray source changed")
    state = at.install(folder, check_meshes=check_meshes)
    try:
        cdo = state["cdo"]
        state["scaleDefaults"] = {}
        for key in ("AllowSkinScale", "SkinScaleExtents"):
            v = cdo.get_editor_property(key)
            state["scaleDefaults"][key] = v.copy() if hasattr(v, "copy") else v
        lo, hi = plan["extents"]
        old = state["scaleDefaults"]["SkinScaleExtents"]
        at._prop(cdo, "AllowSkinScale", True, u)
        at._prop(cdo, "SkinScaleExtents", type(old)(lo, hi), u)
        current = cdo.get_editor_property("SkinScaleExtents")
        if not cdo.get_editor_property("AllowSkinScale") or not all(
            math.isclose(x, y, abs_tol=1e-6)
            for x, y in zip((current.x, current.y), (lo, hi))
        ):
            raise RuntimeError("could not enable native scale")
        state["summary"].update(
            originalAllowScale=bool(state["scaleDefaults"]["AllowSkinScale"]),
            originalExtents=[old.x, old.y],
            allowScale=True,
            extents=[current.x, current.y],
            nativeBse=plan["totals"]["bse"],
        )
        return state
    except Exception:
        restore(state)
        raise


def restore(state):
    import unreal as u

    if not state.get("active"):
        return False
    cdo = state["cdo"]
    try:
        for key, original in state.get("scaleDefaults", {}).items():
            at._prop(cdo, key, original, u)
            if cdo.get_editor_property(key) != original:
                raise RuntimeError(("theme property failed to restore", key))
    finally:
        at.restore(state)
    return True


if __name__ == "__main__":
    prepare()
