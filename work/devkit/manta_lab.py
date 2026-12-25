"""White Ray runs only in its own 5.8 TestMapArea.

Use a new alphanumeric session name. Run one command at a time, for example
    python -B -X utf8 work/devkit/manta_lab.py start ray2
    python -B -X utf8 work/devkit/manta_lab.py status ray2
    python -B -X utf8 work/devkit/manta_lab.py mount ray2
    python -B -X utf8 work/devkit/manta_lab.py play ray2
    python -B -X utf8 work/devkit/manta_lab.py init ray2
    python -B -X utf8 work/devkit/manta_lab.py build ray2 run1

Wait for the editor before mount and for the player before init. Build is
asynchronous. Inspect work/output/manta-pie/ray2/run1/progress.json until
done. Use 'probe ray2' on a partial build, then 'restore ray2' and 'stop ray2'.
For each additional plan use play, install (instead of init), build, optional
probe, restore, stop. Reproduce the recorded scale coupon with
    python -B -X utf8 work/devkit/manta_lab.py build ray2 scale --method menu
Finally run 'shutdown ray2', wait for process exit and run 'cleanup ray2'.
"""

import argparse
import json

import cq_studio as studio

studio.BASE = studio.MODULE.parent / "output/manta-pie"
studio.EXTRA = {
    k: v
    for k, v in studio.EXTRA.items()
    if k
    in (
        "ElvenStructureSkins",
        "Skins_ModernPlaster",
        "OrientalSanctum",
        "ArkitectsParadise",
        "Trees",
        "Vines",
        "SkinKAWGreenHouse",
    )
}

PLANS = (
    "run1",
    "west",
    "east",
    "jetty",
    "lower",
    "deck",
    "aligned",
    "scale",
    "base185",
)
CAPTURE = ("shoot", "sweep", "control", "refresh", "detail", "collision")
PIE = CAPTURE + ("init", "install", "build", "probe", "restore")
SESSION = (
    "start",
    "mount",
    "play",
    "status",
    "stop",
    "shutdown",
    "cleanup",
    "pie",
    "edit",
)

PRELUDE = """
import builtins, json, sys
if str(module) not in sys.path:
    sys.path.insert(0, str(module))
import manta_theme as mt
base = folder.parent
if hasattr(builtins, 'ark_architect_hammer_58'):
    raise RuntimeError('Wait for the hammer to stop before inspecting or restoring the theme')
if getattr(getattr(builtins, 'rayStudio', None), 'handle', None) is not None:
    raise RuntimeError('Photography still in progress')
"""

READY = """
gd = unreal.PrimalGameData.bp_get_game_data()
if not gd or gd.get_class().get_path_name() != pgd_name or not unreal.GameplayStatics.get_player_pawn(owned_world, 0):
    raise RuntimeError('Atelier GameData or player not ready')
slot = gd.loaded_custom_cosmetic_skins[mt.at.SLOT]
entries = slot.object_skin_entries
if len(entries) != 1 or 'CosmeticID=7301,' not in entries[0].export_text() or mt.at.SKIN not in entries[0].export_text():
    raise RuntimeError('Unexpected Atelier registration')
"""

INSTALL = """
if hasattr(builtins, 'rayTheme'):
    raise RuntimeError('Atelier is already present. Restore it first.')
if first:
    import manta_native
    if (folder/'sourceCheck.json').exists():
        raise RuntimeError('Already audited. Use install for subsequent PIE runs.')
    source_check = manta_native.audit(base, folder, False)
builtins.rayTheme = mt.install(base, check_meshes=True)
summary = builtins.rayTheme['summary']
RESULT = dict(installed=summary)
if first:
    (folder/'installed.json').write_text(json.dumps(summary), encoding='utf8')
    RESULT.update(source=source_check, atelier=manta_native.audit(base, folder, True))
"""

BUILD = """
if not getattr(builtins, 'rayTheme', {}).get('active'):
    raise RuntimeError('Install the White Ray theme first')
if hasattr(builtins, 'rayTrial'):
    raise RuntimeError('Each build requires its own empty PIE')
plans = base/'plans'
source = plans/(key+'.json')
indices = plans/(key+'-ids.json')
if key == 'base185' and not (source.is_file() and indices.is_file()):
    source = plans/'deck.json'
    scene = json.loads((folder/'deck/scene.json').read_bytes())
    ids = sorted(scene['stages'][0]['builtOrder'])
    if len(ids) != 185:
        raise ValueError(('deck result does not reproduce base185', len(ids)))
else:
    ids = json.loads(indices.read_bytes())
count = len(json.loads(source.read_bytes())['entries'])
if not ids or any(type(i) is not int or not 0 <= i < count for i in ids) or len(set(ids)) != len(ids):
    raise ValueError('Invalid White Ray source indices')
ns = {}
for name in ('verdict', 'scene', 'rose_sequence', 'finish_sequence', 'rose_study_pie', 'atelier_palace_pie', 'manta_trial'):
    path = module/(name+'.py')
    exec(compile(path.read_text('utf-8-sig'), str(path), 'exec'), ns)
RESULT = ns['launch_ray'](ops, folder/key, source, method, ids)
"""

PROBE = """
import manta_probe
trial = builtins.rayTrial
if trial.folder.parent != folder or trial.world != owned_world or not trial.progress['done']:
    raise RuntimeError('Expected a completed trial in this PIE')
report = manta_probe.manta_probe(trial)
(trial.folder/'probe.json').write_text(json.dumps(report, ensure_ascii=False), encoding='utf8')
RESULT = {k:v for k,v in report.items() if k!='issues'}
"""

RESTORE = """
trial = getattr(builtins, 'rayTrial', None)
if trial is not None and (trial.folder.parent != folder or not trial.progress['done']):
    raise RuntimeError('Unexpected or active trial')
state = getattr(builtins, 'rayTheme', None)
restored = mt.restore(state) if state is not None else False
for attr in ('rayStudio', 'rayTrial', 'rayTheme'):
    if hasattr(builtins, attr):
        delattr(builtins, attr)
RESULT = dict(restored=restored)
"""


PHOTO = """
import manta_studio as ms
if not getattr(builtins,'rayTheme',{}).get('active'):
    raise RuntimeError('Missing test theme')
if action in ('shoot','sweep'):
    trial=builtins.rayTrial
    assert trial.folder.parent==folder and trial.world==owned_world and trial.progress['done']
    if action=='sweep':
        import manta_probe
        RESULT=manta_probe.sweep(trial)
    else:
        RESULT=ms.photograph(trial)
elif action=='control':
    assert not hasattr(builtins,'rayTrial') and not hasattr(builtins,'rayStudio')
    RESULT=ms.control(ops,owned_world,folder,ms.VIEWS)
else:
    o=builtins.rayStudio
    assert not hasattr(builtins,'rayTrial') and o.world==owned_world and o.progress['status']=='done'
    if action=='refresh':
        assert o.base==folder/'visual'
        out=folder/'scaled'
        out.mkdir()
        o.base=out
        RESULT=o.start(ms.refresh(o,out,ms.VIEWS))
    elif action=='detail':
        assert o.base==folder/'scaled'
        views=[dict(name='left',caption='左翼卷角接缝',eye=[-3180,3370,3020],aim=[-1550,1600,1800],fov=50),
               dict(name='right',caption='右翼卷角接缝',eye=[2340,3420,2590],aim=[1430,1600,1800],fov=52)]
        o.dir=o.base/'detail'
        o.dir.mkdir()
        RESULT=o.start(o.capture(views))
    elif action=='collision':
        import manta_collision as mc
        assert o.base==folder/'scaled'
        RESULT=dict(stats=mc.collision(o),pairs=mc.isolate(o),check=mc.scale_test(o))
    else:
        raise ValueError(action)
"""


def pie_script(command, key=None, method=None):
    if command in CAPTURE:
        return PRELUDE + READY + f"action={command!r}\n" + PHOTO
    if command == "restore":
        return PRELUDE + RESTORE
    if command == "probe":
        return PRELUDE + PROBE
    if command in ("init", "install"):
        return PRELUDE + READY + f"first={command == 'init'!r}\n" + INSTALL
    if command != "build" or key not in PLANS or method not in (None, "menu", "build"):
        raise ValueError("Invalid White Ray request")
    method = method or ("menu" if key in ("aligned", "base185") else "build")
    return PRELUDE + READY + f"key={key!r}\nmethod={method!r}\n" + BUILD


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("command", choices=SESSION + PIE)
    parser.add_argument("session", nargs="?", default="ray1")
    parser.add_argument(
        "plan",
        nargs="?",
        help="build plan: " + ", ".join(PLANS) + ". For pie/edit: script path.",
    )
    parser.add_argument(
        "--method",
        choices=("menu", "build"),
        help="build only. Defaults to menu for aligned/base185, build otherwise.",
    )
    args = parser.parse_args()
    cmd = args.command
    if not args.session.isalnum():
        parser.error("Use an alphanumeric session name")
    if cmd == "build" and args.plan not in PLANS:
        parser.error("build requires a plan name: " + ", ".join(PLANS))
    if args.method and cmd != "build":
        parser.error("--method requires build")
    if args.plan and cmd not in ("build", "pie", "edit"):
        parser.error("Unexpected argument: " + args.plan)
    w = studio.open_studio(args.session)
    try:
        if cmd in PIE:
            status = w.connect()
            w.play = status.get("playing")
            if not w.play or not status.get("pieStartedByTool"):
                raise RuntimeError("Expected the dedicated White Ray PIE session")
            result = w.call(pie_script(cmd, args.plan, args.method))
        else:
            result = w.request(cmd)
        print(json.dumps(result, ensure_ascii=False, default=str))
    finally:
        w.server.EDITOR.close()


if __name__ == "__main__":
    main()
