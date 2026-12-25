"""Offline packaging and dedicated TestMapArea driver for White Ray landing trials."""

import json
import math
import sys
from copy import deepcopy

import manta_lab as lab
import manta_theme as mt

BASE = mt.BASE
ROOT = BASE.parent / "ray-dock"
read = mt.at._read


def save(path, obj):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf8")


def theme():
    pack = read(BASE / "theme.json")
    plan = read(BASE / "plan.json")
    idx = BASE.parent / "skins/index"
    regs = next(
        r
        for r in read(idx / "registrations.json")
        if (r["id"], r["cid"]) == (1375642, 48115)
    )
    catalog = read(idx / "all-catalog.json")
    shapes = read(idx / "all-shapes.json")
    i, row = next(
        (i, r)
        for i, r in enumerate(catalog["sets"])
        if (r["id"], r["cid"]) == (1375642, 48115)
    )
    db = read(mt.WORK / "snap/catalog.json")["classes"]
    for tag, host in [("Ramp", "Ramp_Tek"), ("Roof", "TekRoof_SM")]:
        path = f"/Game/PrimalEarth/Structures/TekTier/{host}.{host}_C"
        assert db[path]["tag"] == tag
        pack["tags"][path] = tag
        parts, warnings = mt.at._recipe(row, regs, tag, 24, ())
        look = next(
            x
            for x in catalog["looks"]
            if x["s"] == i
            and x["tag"].casefold() == tag.lower()
            and 24 in [x["n"], *x.get("aliases", [])]
        )
        opt = dict(
            mod=1375642,
            cid=48115,
            tag=tag,
            n=24,
            flags=[],
            hits=0,
            source=regs["skin"],
            offset=1,
            parts=parts,
            warnings=warnings,
        )
        assert mt.at._verify_part_transforms(opt, look, shapes) < 0.001
        pack["options"].append(opt)
        plan["added"][tag] = 1
    plan["totals"]["options"] = len(pack["options"])
    plan["totals"]["components"] = sum(len(o["parts"]) for o in pack["options"])
    save(ROOT / "theme.json", pack)
    save(ROOT / "plan.json", plan)
    print("Theme options", len(pack["options"]))


def positions(seam, delta):
    x, y = seam
    cams = []
    for a in ([0, 180] if x <= 0 else [180, 0]) + [-90, 90]:
        c, s = round(math.cos(math.radians(a))), round(math.sin(math.radians(a)))
        for f in (0, -100, 100, -205, 205):
            cams.append(
                [
                    x - (1933.249 + f) * c - 52 * s,
                    y - (1933.249 + f) * s + 52 * c,
                    118,
                    -4.5,
                    a,
                ]
            )
    for a in [0, 180, -90, 90]:
        c, s = round(math.cos(math.radians(a))), round(math.sin(math.radians(a)))
        for f in (0, 150, -150):
            cams.append(
                [
                    delta[0] - (1933.249 + f) * c - 52 * s,
                    delta[1] - (1933.249 + f) * s + 52 * c,
                    118,
                    -4.5,
                    a,
                ]
            )
    return cams[20:] + cams[:20]


def package(key, sections, fast=False, stock=False):
    state = mt.at.offline(ROOT)
    parts = []
    source = []
    count = 0
    for j, (section, pin, seam) in enumerate(sections):
        t = deepcopy(section["template"])
        rows = t["entries"]
        zones = section["zones"].copy()
        delta = section["offset"]
        if j:
            idx = next(
                i
                for i, e in enumerate(rows)
                if e["structure"].endswith("Floor_Tek_C")
                and [e["loc"][k] + b for k, b in zip("xyz", delta)] == list(pin)
            )
            for arr in (rows, zones):
                arr.insert(0, arr.pop(idx))
            t["snapOverrides"] = [0]
        else:
            t["snapOverrides"] = []
        assert len(zones) == len(rows) and len(rows) <= 2000
        assert all(
            abs(e["loc"][axis]) <= r
            for e in rows
            for axis, r in zip("xyz", (4500, 4500, 6000))
        )
        ids = list(range(count, count + len(rows)))
        count += len(rows)
        off = [d - b for d, b in zip(delta, sections[0][0]["offset"])]
        source.append(dict(template=t, offset=delta, zones=zones, ids=ids))
        parts.append(
            dict(
                ids=ids,
                template=t if stock else mt.convert(t, state),
                offset=off,
                poses=positions(seam, off) if j else [],
            )
        )
        if delta[0]:
            parts[-1]["clearStand"] = [0, 2160, 115]
    job = dict(
        id=key,
        parts=parts,
        labSpeed="quick",
        how=["build" if (fast or stock) else "menu"] * len(parts),
        stockSkins=stock,
        useExactItem=True,
        ledge=False,
        snapTest=True,
    )
    return job, source


def action(session, cmd, key="", sections=None, fast=False, stock=False, *, prepared=None):
    if not session.isalnum() or (cmd == "build" and not key.isalnum()):
        raise ValueError("Use a fresh alphanumeric session and trial name")
    w = lab.studio.open_studio(session)
    try:
        if cmd == "build":
            job, source = prepared if prepared is not None else package(key, sections, fast, stock)
            out = w.folder / key
            out.mkdir(exist_ok=False)
            save(out / "source.json", source)
            save(out / "job.json", job)
        status = w.connect()
        w.play = status.get("playing")
        assert w.play and status.get("pieStartedByTool")
        pre = lab.PRELUDE + lab.READY + f'base=base.parent/{ROOT.name!r}\n'
        if cmd == "install":
            script = lab.INSTALL
            if ROOT.name in ("ray-luna", "ray-tide") or ROOT.name.startswith("ray-fin-"):
                script = script.replace("mt.install(base,", "mt.install(base, source=base/'master.json',")
            code = pre + "first=False\n" + script
        elif cmd == "build":
            code = (
                pre
                + f"assert bool(getattr(builtins,'rayTheme',{{}}).get('active')) == {not stock!r}\n"
                + """
ns={}
for name in ('verdict','scene','rose_sequence','finish_sequence','rose_study_pie','atelier_palace_pie','manta_trial','ray_dock'):
    path=module/(name+'.py')
    exec(compile(path.read_text('utf-8-sig'),str(path),'exec'),ns)
"""
                + f"RESULT=ns['start_dock'](ops,folder/{key!r})"
            )
        elif cmd == "photo":
            sys.path.insert(0, str(mt.WORK.parent / "tools"))
            import ray_dock_publish as shots

            code = (
                pre
                + f"views={shots.VIEWS!r}\n"
                + """
import manta_studio as ms
trial=builtins.rayTrial
assert trial.progress['done'] and trial.folder.parent==folder and trial.world==owned_world
o=ms.RayPhotographer.__new__(ms.RayPhotographer)
out=trial.folder/'native'
out.mkdir()
from copy import copy
framed=copy(trial)
framed.base=trial.completed[0]['origin']
o.native(framed,out)
builtins.rayStudio=o
views+=ms.poses('fly garden underwing')
o.start(o.capture(views))
RESULT=len(views)
"""
            )
        else:
            code = lab.pie_script(cmd)
        print(str(w.call(code))[:400])
    finally:
        w.server.EDITOR.close()


def cases(names, coupon=False):
    pieces = read(ROOT / "pieces.json")
    result = []
    for name in names.split("+"):
        section = pieces[name]
        pin, seam = {
            "hub": (None, None),
            "left": ((-1500, 0, 0), (-1350, 0)),
            "right": ((1500, 0, 0), (1350, 0)),
            "tail": ((0, -2400, 0), (0, -2250)),
        }[name]
        if coupon:
            t = section["template"]
            keep = [
                i
                for i, e in enumerate(t["entries"])
                if e["structure"].endswith("Floor_Tek_C")
            ]
            t["entries"] = [t["entries"][i] for i in keep]
            section["zones"] = [section["zones"][i] for i in keep]
        result.append((section, pin, seam))
    return result


if __name__ == "__main__":
    if sys.argv[1] == "theme":
        theme()
    elif sys.argv[1] == "build":
        action(
            sys.argv[2],
            "build",
            sys.argv[3],
            cases(sys.argv[4], "coupon" in sys.argv),
            "fast" in sys.argv,
            "stock" in sys.argv,
        )
    else:
        action(sys.argv[2], sys.argv[1])
