"""Rebind the first White Ray's wing geometry to snapped decorative hosts.

One local temporary variant per pack. Keep all original material slots, dyes
and BSE scales. No component is placed by the verification/camera code.
"""

from collections import defaultdict
from copy import deepcopy
from hashlib import sha256
import manta_theme as mt

at = mt.at


def assemble(folder, job, source, joined=False):
    original = at._read(mt.SOURCE)
    zones = at._read(mt.SOURCE.with_name("zones.json"))["zones"]
    provider = at.offline(mt.BASE)
    plan = at._read(folder / "plan.json")
    pack = at._read(folder / "theme.json")
    wing = [i for i, z in enumerate(zones) if z.startswith("左翼 ·")]
    assert wing == list(range(736, 1056))
    groups = defaultdict(list)
    for i in wing:
        e = original["entries"][i]
        mod, cid, tag, n, flags = at._key(e, provider["theme"]["tags"])
        assert mod == 1375642 and cid == 48115
        groups[tuple(e["colors"]), tag, n].append(i)
    live = job["parts"][0]["template"]["entries"]
    if joined:
        proto = at._read(mt.WORK / "output/fin/root.json")["template"]["entries"][-1]
        assert len(live) == 365
        for y in (-300, 0, 300):
            assert any(
                e["structure"].endswith("Ceiling_Tek_C")
                and e["loc"] == dict(x=-1200, y=y, z=1550)
                for e in live
            )
    else:
        proto = source[0]["template"]["entries"].pop()
        source[0]["zones"].pop()
        live.pop()
    # The template's local origin coincides with the single pier at X=-1200.
    # Pitch 90 on each of the hosts cancels the native -90 DecorBox corrector.
    base = plan["expectedPrefix"]["DecorBox_Small"]
    count = plan["added"]["DecorBox_Small"]
    records = []

    def factor(index):
        fields = at._key(original["entries"][index], provider["theme"]["tags"])[-1]
        return float(fields[0].split("|")[-1]) if fields else 1.0

    for (colors, tag, n), indices in groups.items():
        look = provider["lookup"][1375642, 48115, tag, n, ()]
        assert len(look["parts"]) == 1
        indices.sort(key=lambda i: -original["entries"][i]["loc"]["x"])
        for start in range(0, len(indices), 7):
            batch = indices[start : start + 7]
            scale = max(factor(i) for i in batch)
            flags = [f"BSE^0|0|0|{scale:g}"] if scale != 1 else []
            assert 0.1 <= scale <= 5
            j = len(records)
            # Spread mounts along three neighbouring slabs. Keep access
            # through their centre line clear where possible.
            loc = [-100 + (j % 5) * 50, -390 + (j // 5) * 70, 1564]
            assert abs(loc[1]) < 438
            parts = []
            for idx in batch:
                orig = original["entries"][idx]
                part = deepcopy(look["parts"][0])
                rot = at._matrix([orig["rot"][k] for k in ("pitch", "yaw", "roll")])
                local = at._matrix(part["rot"])
                target = [orig["loc"][a] + x for a, x in zip("xyz", (1200, 0, 0))]
                # Invert the scale which ScaleSkin applies to MeshLoc and
                # MeshScale at completion. Preserve mesh pivots in source space.
                factor_ratio = factor(idx) / scale
                part["loc"] = [
                    (v - o) / scale + factor_ratio * at._dot(row, part["loc"])
                    for v, o, row in zip(target, loc, rot)
                ]
                part["scale"] = [s * factor_ratio for s in part["scale"]]
                part["rot"] = at._orientation(
                    [[at._dot(row, col) for col in zip(*local)] for row in rot]
                )
                parts.append(part)
            count += 1
            opt = dict(
                mod=1375642,
                cid=48115,
                tag="DecorBox_Small",
                n=10000 + j,
                flags=[],
                hits=1,
                source=look["source"],
                offset=count,
                parts=parts,
                warnings=[],
            )
            pack["options"].append(opt)
            if joined:
                loc[0] -= 1200
            entry = deepcopy(proto)
            entry.update(
                loc=dict(zip("xyz", loc)),
                colors=list(colors),
                skin=at.SKIN,
                skinId=at.SLOT,
                skinVariant=at.CID,
            )
            entry["skinData"]["stringParams"] = [f"VRT^{base + count}", *flags]
            live.append(entry)
            source[0]["zones"].append(zones[batch[0]])
            records.append(
                dict(
                    host=len(live) - 1,
                    variant=base + count,
                    sourceIds=batch,
                    bse=scale,
                    zone=zones[batch[0]],
                )
            )
    assert sorted(k for group in records for k in group["sourceIds"]) == wing
    # Leave built-in providers unchanged. Only this PIE's transient 7301
    # class defaults receive the extra runtime variants.
    plan["added"]["DecorBox_Small"] = count
    factors = [
        float(v.split("|")[-1])
        for e in live
        for v in e["skinData"]["stringParams"]
        if v.startswith("BSE^")
    ]
    plan["totals"].update(
        total=len(live),
        bse=len(factors),
        boxesBse=len(factors),
        minScale=min(factors),
        maxScale=max(factors),
        options=len(pack["options"]),
        components=sum(len(o["parts"]) for o in pack["options"]),
    )
    ids = list(range(len(live)))
    job["parts"][0]["ids"] = ids
    source[0]["ids"] = ids
    source[0]["template"] = deepcopy(job["parts"][0]["template"])
    source[0]["template"]["description"] = (
        "本机 PIE 专用。依赖当前实验统一主题和左翼变体表。"
    )
    job["parts"][0]["template"] = source[0]["template"]
    at._save(
        folder / "layout.json",
        dict(
            origin=[0 if joined else -1200, 0, 0],
            groups=records,
            sha256=sha256(mt.SOURCE.read_bytes()).hexdigest(),
        ),
    )
    at._save(folder / "theme.json", pack)
    at._save(folder / "plan.json", plan)
    at._save(folder / "unified.json", source[0]["template"])
    print(plan["totals"])
