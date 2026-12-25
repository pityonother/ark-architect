"""Two stock hammer passes in a disposable DevKit session, transient local variants."""

from copy import deepcopy
import sys
import shutil
import manta_theme as mt
import ray_run as rr

at = mt.at
D = mt.BASE.parent / "ray-tide"
read, save = rr.read, rr.save


def prod(a, b):
    return [[at._dot(r, c) for c in zip(*b)] for r in a]


def rotate(e):
    r = at._matrix([e["rot"][a] for a in ["pitch", "yaw", "roll"]])
    if "DecorBox" in e["structure"]:
        r = prod(r, at._matrix([-90, 0, 0]))
    return r


def assemble():
    import tide_design as td

    design = td.Design().build()
    sections = rr.cases("hub+tail")
    master = deepcopy(design.hub["template"])
    master["entries"] = [
        td.world(s, i) for s, _, _ in sections for i in range(len(s["zones"]))
    ]
    save(D / "master.json", master)
    mt.prepare(D, source=D / "master.json")
    job, source = rr.package("tide", sections)
    # The default aim point is adjacent to the west gallery footing at
    # (-1800, 0). Walk the test character clear before firing the first pass.
    job["parts"][0]["clearStand"] = [0, 2190, 115]
    base = at.offline(mt.BASE)
    luna = at.offline(td.OUT / "ray-luna")
    pack = read(D / "theme.json")
    plan = read(D / "plan.json")
    records = []
    visual = []
    for seq, link in enumerate(design.links):
        part = job["parts"][link["side"]]
        j = link["local"]
        idx = part["ids"][j]
        dst = part["template"]["entries"][j]
        seed = master["entries"][idx]
        assert td.pos(seed) == td.pos(td.world(source[link["side"]], j))
        tag = pack["tags"][dst["structure"]]
        inv = list(zip(*rotate(seed)))
        scale = td.factor(seed)
        pieces = []
        entries = (
            link["items"] if link["items"] else [td.OLD[i] for i in link["sourceIds"]]
        )
        shifts = {td.clearance(i) for i in link["sourceIds"]} or {0}
        assert len(shifts) == 1
        shift = shifts.pop()
        for e in entries:
            provider = luna if link["items"] else base
            key = mt._key(e, provider["theme"]["tags"])
            opt = provider["lookup"][key]
            assert td.dye(e["colors"]) == dst["colors"]
            for mesh in opt["parts"]:
                m = deepcopy(mesh)
                rot = rotate(e)
                world = prod(rot, at._matrix(m["rot"]))
                target = [
                    x - y + td.factor(e) * at._dot(row, m["loc"])
                    for x, y, row in zip(td.pos(e), td.pos(seed), rot)
                ]
                target[2] += shift
                m.update(
                    rot=at._orientation(prod(inv, world)),
                    loc=[at._dot(row, target) / scale for row in inv],
                    scale=[x * td.factor(e) / scale for x in mesh["scale"]],
                )
                pieces.append(m)
        count = plan["added"][tag] + 1
        plan["added"][tag] = count
        num = plan["expectedPrefix"].get(tag, 0) + count
        assert num < 255
        pack["options"].append(
            dict(
                mod=1375642,
                cid=48115,
                n=20000 + seq,
                offset=count,
                tag=tag,
                hits=1,
                flags=[],
                source=opt["source"],
                parts=pieces,
                warnings=[],
            )
        )
        params = dst["skinData"]["stringParams"]
        assert params[0].startswith("VRT^")
        params[0] = "VRT^" + str(num)
        r = dict(
            host=idx,
            zone=link["zone"],
            sourceIds=link["sourceIds"],
            bse=scale,
            variant=num,
        )
        if r["sourceIds"]:
            if shift:
                r["shift"] = [0, 0, shift]
            records.append(r)
        else:
            visual.append(dict(r, items=entries))
    plan["totals"].update(
        components=sum(len(opt["parts"]) for opt in pack["options"]),
        options=len(pack["options"]),
    )
    save(D / "plan.json", plan)
    save(D / "theme.json", pack)
    save(D / "job.json", job)
    for part, src in zip(job["parts"], source):
        assert part["ids"] == src["ids"]
        src["template"] = part["template"]
    save(D / "source.json", source)
    unified = deepcopy(master)
    unified["entries"] = [td.world(s, i) for s in source for i in range(len(s["ids"]))]
    save(D / "unified.json", unified)
    save(D / "tide.json", dict(groups=records, lighting=visual, rooms=design.rooms))
    print(plan["totals"], plan["added"])


def photo(session, out, profile):
    lab = rr.lab
    w = lab.studio.open_studio(session)
    try:
        status = w.connect()
        w.play = status.get("playing")
        assert w.play and status.get("pieStartedByTool")
        print(
            w.call(
                lab.PRELUDE
                + lab.READY
                + f"destname={out!r}\nprofile={profile!r}\n"
                + """
import ray_lighting as lighting
import importlib
importlib.reload(lighting)
trial=builtins.rayTrial
assert trial.progress['done'] and trial.folder.parent==folder and trial.world==owned_world
assert trial.payload['state']=='complete'
dest=base.parent/'ray-tide'
views=json.loads((dest/(profile+'.json')).read_bytes())
lamps=json.loads((dest/'lights.json').read_bytes())
RESULT=lighting.start(trial,views,lamps if profile!='moon' else [],out_name=destname,day_ev=0.06,night_ev=.55,gain=1.18 if profile!='moon' else 0,bounce=profile!='moon')
"""
            )
        )
    finally:
        w.server.EDITOR.close()


def main(argv):
    rr.ROOT = D
    if argv == ["prepare"]:
        assemble()
        return
    op, session, *rest = argv
    if op == "install":
        rr.action(session, "install")
    elif op == "build":
        (key,) = rest
        j = read(D / "job.json")
        j["id"] = key
        rr.action(session, "build", key, prepared=(j, read(D / "source.json")))
        trial = mt.BASE / session / key
        for file in (
            "tide.json",
            "walk-paths.json",
            "master.json",
            "theme.json",
            "plan.json",
            "lights.json",
        ):
            shutil.copy2(D / file, trial / file)
    elif op == "photo":
        photo(session, *rest)
    else:
        raise ValueError(op)


if __name__ == "__main__":
    main(sys.argv[1:])
