"""White Ray cantilever lab. Never spawn a structure except via the hammer."""

import sys
import ray_run as rr
import manta_theme as mt

OUT = mt.WORK / "output"


def prepare(kind):
    folder = rr.ROOT
    if kind == "join":
        section = rr.read(OUT / "manta-pie/rayLuna1/fit2/source.json")[0]
        section["template"]["name"] = "白鳐 · 凌波 | 霁月主厅与左翼"
    else:
        section = rr.read(OUT / "fin" / ("root.json" if kind == "arc" else "sail.json"))
    rr.save(folder / "master.json", section["template"])
    mt.prepare(folder, source=folder / "master.json")
    package, source = rr.package(kind, [(section, None, None)])
    if kind != "sail":
        import fin_arc

        fin_arc.assemble(folder, package, source, kind == "join")
    rr.save(folder / "job.json", package)
    rr.save(folder / "source.json", source)
    print("assembled", len(package["parts"][0]["ids"]))


def main(args):
    op, session, kind, *rest = args
    assert kind in ("sail", "arc", "join")
    rr.ROOT = OUT / ("ray-fin-" + kind)
    if op == "prepare":
        prepare(kind)
    elif op == "install":
        rr.action(session, "install")
    elif op == "build":
        job = rr.read(rr.ROOT / "job.json")
        src = rr.read(rr.ROOT / "source.json")
        key = rest[0]
        job["id"] = key
        rr.action(session, "build", key, prepared=(job, src))
    elif op == "photo":
        lab = rr.lab
        w = lab.studio.open_studio(session)
        try:
            s = w.connect()
            w.play = s.get("playing")
            assert w.play and s.get("pieStartedByTool")
            print(
                w.call(
                    lab.PRELUDE
                    + lab.READY
                    + f"kind={kind!r}\n"
                    + """
import ray_lighting as lighting
trial=builtins.rayTrial
assert trial.progress['done'] and trial.folder.parent==folder and trial.world==owned_world
assert trial.payload['state']=='complete'
views=json.loads((base.parent/'fin'/(kind+'-views.json')).read_bytes())
RESULT=lighting.start(trial,views,[],gain=0)
"""
                )
            )
        finally:
            w.server.EDITOR.close()
    else:
        raise ValueError(op)


if __name__ == "__main__":
    main(sys.argv[1:])
