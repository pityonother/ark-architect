"""Photograph either native construction OR a separate explanatory visual control."""

from pathlib import Path
import builtins
import unreal as U
import cq_set
import scene

G = U.GameplayStatics


def sample(root, ids, actors, origin, mode):
    rows = []
    for i, a in zip(ids, actors, strict=True):
        d = scene.Test.actor_record(a, True)
        d.update(hidden=bool(a.hidden), actorScale=a.get_actor_scale3d().to_tuple())
        rows.append(dict(index=i, actual=d))
    meta = dict(
        origin=origin.to_tuple(),
        yaw=0,
        mode=mode,
        n=len(rows),
        visible=sum(not r["actual"]["hidden"] for r in rows),
        withVrt=sum(
            any(s.startswith("VRT^") for s in r["actual"]["skinStrings"]) for r in rows
        ),
        withBse=sum(
            any(s.startswith("BSE^") for s in r["actual"]["skinStrings"]) for r in rows
        ),
    )
    cq_set.save(root / "audit.json", dict(meta=meta, entries=rows))
    return meta


def poses(names):
    p = Path(__file__).resolve().parents[1] / "desktop/white-ray.json"
    views = {v["name"]: v for v in cq_set.read(p)}
    return [views[k] for k in names.split()]


class RayPhotographer(cq_set.Set):
    def frame(self, view):
        super().frame(view)
        # LookAt in this DevKit chooses roll -90 degrees near the vertical.
        if view["name"] == "top":
            r = U.MathLibrary.find_look_at_rotation(
                U.Vector(*view["eye"]), U.Vector(*view["aim"])
            )
            self.cam.set_actor_rotation(U.Rotator(0, r.pitch, r.yaw), True)

    def native(self, trial, folder):
        assert trial.progress["done"] and trial.ops.is_valid(trial.world)
        trial.check_world()
        self.ops, self.world, self.pc, self.pawn = (
            trial.ops,
            trial.world,
            trial.pc,
            trial.pawn,
        )
        self.base = folder
        self.origin = U.Vector(*trial.base)
        m = {v: int(k) for k, v in cq_set.read(trial.folder / "names.json").items()}
        by_id = {m[a.get_name()]: a for a in trial.structures() if a.get_name() in m}
        assert len(by_id) == len(m) == len(trial.structures())
        self.actors = list(by_id.values())
        self.ids = list(by_id)
        self.entries = [{} for _ in self.actors]
        self.handle = None
        self.cam = self.ops.spawn(
            self.world, "/Script/Engine.CameraActor", self.origin + U.Vector(0, 0, 6400)
        )
        self.lens = self.cam.get_component_by_class(U.CameraComponent)
        self.lens.set_editor_property("constrain_aspect_ratio", False)
        self.pc.set_view_target_with_blend(self.cam, 0)
        # Hide the remaining placement ghosts and the player for photography only.
        for obj in [*trial.tools(), self.pawn, self.pawn.current_weapon]:
            if obj and self.ops.is_valid(obj):
                obj.set_actor_hidden_in_game(True)
        self.dir = folder / "photos"
        self.dir.mkdir(exist_ok=True)
        self.studio()
        return sample(folder, self.ids, self.actors, self.origin, "native")

    def control(self, base, names):
        # Dedicated empty PIE; never fill gaps in the hammer's scene.
        self.origin = U.Vector(23000, 18000, 48)
        self.entries = cq_set.read(base / "unified.json")["entries"]
        self.dir = self.output
        self.state = builtins.rayTheme
        views = poses(names)
        self.frame(views[0])
        self.report(phase="layout")
        for i, e in enumerate(self.entries):
            self.actor(e)
            if i % 90 == 89:
                self.report(placed=i + 1)
                yield 0
        yield 0.5
        self.report(phase="apply")
        ok = 0
        for i, (a, e) in enumerate(zip(self.actors, self.entries)):
            ok += int(bool(self.apply(a, e)))
            if i % 75 == 74:
                self.report(applied=ok)
                yield 0
        self.report(placed=len(self.actors), applied=ok)
        yield 2
        a = sample(
            self.base,
            range(len(self.actors)),
            self.actors,
            self.origin,
            "visualControl",
        )
        self.report(phase="shots", sample=a)
        yield from self.capture(views)


VIEWS = "hero front fly wing top tail court garden arrival inside underwing room span balcony view"


def photograph(trial):
    key = trial.folder.name
    if key == "run1":
        views = poses("hero front tail wing court arrival inside")
        views.append(
            dict(
                name="foundation",
                caption="原版首锤实际建成",
                eye=[2250, 2800, 2080],
                aim=[-480, -240, 80],
                fov=61,
            )
        )
    elif key == "aligned":
        views = [
            {
                "name": "scale",
                "caption": "倍率试件",
                "eye": [2060, 1935, 1310],
                "aim": [120, 0, 210],
                "fov": 55,
            },
            {
                "name": "side",
                "caption": "侧面",
                "eye": [2120, -90, 700],
                "aim": [0, 0, 210],
                "fov": 66,
            },
            {
                "name": "above",
                "caption": "俯视",
                "eye": [2750, 85, 2870],
                "aim": [180, 0, 125],
                "fov": 36,
            },
        ]
    elif key == "base185":
        views = [
            {
                "name": "base",
                "caption": "主层外观",
                "eye": [3810, 4750, 2870],
                "aim": [-340, -220, 575],
                "fov": 51,
            },
            {
                "name": "deck",
                "caption": "主层第一次对齐",
                "eye": [-3150, 4240, 3280],
                "aim": [-460, -550, 450],
                "fov": 55,
            },
            {
                "name": "side",
                "caption": "翼根结构",
                "eye": [-791, 3190, 1205],
                "aim": [-150, 412, 700],
                "fov": 71,
            },
        ]
    else:
        raise ValueError(key)
    folder = trial.folder
    o = RayPhotographer.__new__(RayPhotographer)
    out = folder / "native"
    out.mkdir(exist_ok=False)
    meta = o.native(trial, out)
    builtins.rayStudio = o
    o.start(o.capture(views))
    return meta


def control(ops, world, session, names):
    out = session / "visual"
    out.mkdir(exist_ok=False)
    o = RayPhotographer(ops, world, out)
    builtins.rayStudio = o
    o.studio()
    return o.start(o.control(session.parent, names))


def refresh(o, out, names):
    """Photography only. Apply the parent's own ScaleSkin after UpdateVariant.
    No scale values are set on actors, components or mesh assets here.
    """
    assert o.handle is not None and len(o.actors) == len(o.entries) == 1982
    assert out == o.base and not (out / "photos").exists()
    o.dir = out / "photos"
    o.dir.mkdir()
    cdo = o.state["cdo"]
    seen = {}
    for i, (e, a) in enumerate(zip(o.entries, o.actors)):
        if not any(s.startswith("BSE^") for s in e["skinData"]["stringParams"]):
            continue
        seen[i] = cdo.call_method("GetSkinScale", args=(a,))
        cdo.call_method("ScaleSkin", args=(a,))
        if len(seen) % 120 == 0:
            o.report(phase="scaling", count=len(seen))
            yield 0
    cq_set.save(out / "readScale.json", seen)
    yield 1.6
    meta = sample(out, range(len(o.actors)), o.actors, o.origin, "visualControl")
    o.report(phase="shots", count=len(seen), sample=meta)
    yield from o.capture(poses(names))
