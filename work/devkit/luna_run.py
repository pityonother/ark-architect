"""CLI for the additive White Ray edition in a dedicated, owned DevKit 5.8 PIE."""

import sys
import ray_run as rr
import manta_theme as mt

rr.ROOT = mt.BASE.parent / "ray-luna"


def main(args):
    task = args[0]
    if task == "theme":
        mt.prepare(rr.ROOT, source=rr.ROOT / "master.json")
        return
    if task == "stage":
        parts = rr.cases("hub+left+right+tail")
        _, source = rr.package("preview", parts)
        rr.save(rr.ROOT / "source.json", source)
        return
    session = args[1]
    if task == "build":
        parts = rr.cases(args[3])
        rr.action(session, "build", args[2], parts, "fast" in args, "stock" in args)
    elif task in ("photo", "detail", "moon", "verify", "reference"):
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
                    + f"task={task!r}\n"
                    + """
import ray_lighting as lighting
trial=builtins.rayTrial
assert trial.progress["done"] and trial.folder.parent==folder and trial.world==owned_world
assert trial.payload['state']=='complete'
dest=base.parent/'ray-luna'
if task=='verify':
    T=unreal.PrimalStructureTemplate
    report=[]
    for path in sorted((dest/'gallery').glob('*.template')):
        data=json.loads(path.with_suffix('.json').read_bytes())
        obj=T.load_template(str(path))
        fresh=json.loads(T.export_template_to_string(obj))
        report.append(dict(file=path.name,count=len(obj.entries),invalidStructures=obj.invalid_structure_count,
                  invalidSkins=obj.invalid_skin_count,rawMatch=fresh==data,
                  entryMatches=sum(a==b for a,b in zip(data['entries'],fresh['entries']))))
    assert len(report)==4 and all(r['rawMatch'] for r in report)
    (trial.folder/'gallery-audit.json').write_text(json.dumps(report),encoding='utf8')
    RESULT=report
else:
    views=json.loads((dest/'angles.json').read_bytes())
    if task=='reference':
        views=[v for v in views if v['name'] in ('hero','glass','crown','wing','arrival')]
    elif task=='moon':
        views=[v for v in views if v['name'] in ('hero','front','crown','wing','arrival')]
    elif task=='detail':
        views=views[26:]
    else:
        views=views[:26]
    RESULT=lighting.start(trial,views,json.loads((dest/'lights.json').read_bytes()),
              out_name='native' if task in ('photo','reference') else task,gain=0 if task=='moon' else 1)
"""
                )
            )
        finally:
            w.server.EDITOR.close()
    else:
        rr.action(session, task)


if __name__ == "__main__":
    main(sys.argv[1:])
