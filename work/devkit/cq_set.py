"""Local TestMapArea photography. Executed in a private PIE world only."""

from collections import Counter
import hashlib
import json
import math
import time
import traceback
from pathlib import Path

import unreal as U
import verdict
import scene

G = U.GameplayStatics


def read(p):
    return json.loads(p.read_text("utf-8-sig"))


def save(p, data):
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    tmp.replace(p)


def design(k):
    library = (
        Path(__file__).resolve().parents[2] / "local-data/collections/changqing-design"
    )
    meta = read(library / "index.json")["items"][k - 1]
    assert k != 6
    source = library / (meta["native"] + ".json")
    assert hashlib.sha256(source.read_bytes()).hexdigest() == meta["hash"]
    t = read(source)
    if k == 8:
        both = read(Path(__file__).resolve().parents[1] / "output/cq-pie/boss.json")
        assert t["entries"] == both["entries"]
        t = both
    return t


class Set:
    def __init__(self, ops, world, base):
        self.ops = ops
        self.world = world
        self.base = base
        self.pc = G.get_player_controller(world, 0)
        self.pawn = G.get_player_pawn(world, 0)
        assert (
            self.pawn
            and self.pc.has_authority()
            and "UEDPIE_0_TestMapArea" in world.get_path_name()
        )
        assert not list(G.get_all_actors_of_class(world, U.PrimalStructure))
        self.pawn.set_actor_hidden_in_game(True)
        self.cam = ops.spawn(
            world, "/Script/Engine.CameraActor", U.Vector(23000, 18000, 1000)
        )
        self.lens = self.cam.get_component_by_class(U.CameraComponent)
        self.lens.set_editor_property("constrain_aspect_ratio", False)
        self.actors = []
        self.origins = {}
        self.cache = {}
        self.k = None
        self.handle = None
        self.output = base / "photos"
        self.output.mkdir(exist_ok=True)
        self.archive = base / "audit"
        self.archive.mkdir(exist_ok=True)
        self.pc.set_view_target_with_blend(self.cam, 0)

    def studio(self):
        # Suppress only the checkerboard floor and test primitives in the
        # disposable world. No Scenic mesh is added to the hammer data.
        self.hidden = [
            a
            for a in G.get_all_actors_of_class(self.world, U.StaticMeshActor)
            if a.get_world() == self.world and not a.hidden
        ]
        for a in self.hidden:
            a.set_actor_hidden_in_game(True)
        self.deck = self.ops.spawn(
            self.world, "/Script/Engine.StaticMeshActor", U.Vector(23000, 18000, 36)
        )
        c = self.deck.static_mesh_component
        c.set_mobility(U.ComponentMobility.MOVABLE)
        c.set_static_mesh(U.load_object(None, "/Engine/BasicShapes/Plane.Plane"))
        c.set_collision_enabled(U.CollisionEnabled.NO_COLLISION)
        self.deck.set_actor_scale3d(U.Vector(3000, 3000, 1))
        mat = U.load_object(
            None, "/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"
        )
        self.floor = c.create_dynamic_material_instance(0, mat)
        self.floor.set_vector_parameter_value(
            "Color", U.LinearColor(0.026, 0.046, 0.067, 1)
        )
        self.sun = G.get_all_actors_of_class(self.world, U.DirectionalLight)[0]
        light = self.sun.get_component_by_class(U.DirectionalLightComponent)
        light.set_mobility(U.ComponentMobility.MOVABLE)
        light.set_intensity(5.5)
        for s in (
            "r.BloomQuality 0",
            "r.MotionBlurQuality 0",
            "r.Tonemapper.Sharpen 0.5",
        ):
            self.console(s)

    def guard(self):
        assert (
            self.world
            == U.get_editor_subsystem(U.UnrealEditorSubsystem).get_game_world()
        )
        assert self.ops.is_valid(self.cam) and self.pc.has_authority()

    def console(self, s):
        U.SystemLibrary.execute_console_command(self.world, s, self.pc)

    def select(self, k):
        self.guard()
        assert not self.actors
        self.k = k
        self.t = design(k)
        self.entries = self.t["entries"]
        z = {
            1: 790,
            2: 790,
            3: 75,
            4: 2320,
            5: 370,
            7: 180,
            8: 4880,
            9: 5420,
            10: 122,
            11: 2150,
            12: 1445,
            13: 166,
            14: 40,
            15: 48,
            16: 48,
        }[k]
        self.origin = U.Vector(23000, 18000, z)
        self.dir = self.output / f"{k:02}"
        self.dir.mkdir(exist_ok=True)

    def frame(self, view):
        if "cutHeight" in view or getattr(self, "cut", False):
            self.cut = "cutHeight" in view
            for a, e in zip(self.actors, self.entries):
                a.set_actor_hidden_in_game(
                    self.cut and e["loc"]["z"] > view["cutHeight"]
                )
        pos = self.origin + U.Vector(*view["eye"])
        aim = self.origin + U.Vector(*view["aim"])
        if hasattr(self, "sun"):
            yaw = math.degrees(math.atan2(aim.y - pos.y, aim.x - pos.x))
            pitch, offset = view.get("sun", (-37, -38))
            self.sun.set_actor_rotation(U.Rotator(0, pitch, yaw + offset), True)
            if "sun" in view or getattr(self, "warm", False):
                self.warm = "sun" in view
                light = self.sun.get_component_by_class(U.DirectionalLightComponent)
                light.set_light_color(
                    U.LinearColor(1, 0.58, 0.28, 1)
                    if self.warm
                    else U.LinearColor(1, 1, 1, 1)
                )
        self.cam.set_actor_location(pos, False, True)
        self.cam.set_actor_rotation(U.MathLibrary.find_look_at_rotation(pos, aim), True)
        self.lens.set_field_of_view(view["fov"])
        self.pc.set_view_target_with_blend(self.cam, 0)

    def shot(self, root, name):
        dest = (root / (name + ".png")).as_posix()
        self.console('Shot Filename="' + dest + '"')

    def clear(self):
        self.guard()
        for a in reversed(self.actors):
            if self.ops.is_valid(a) and a.get_world() == self.world:
                a.net_set_ignore_destruction_effects(True)
                a.destroy_actor()
        self.actors = []

    def verify_visibility(self, view):
        # HiddenInGame is separate from IsVisible on each component.
        # TestMapArea can hide all actors on the far side of a sector.
        bad = [
            i
            for i, (a, e) in enumerate(zip(self.actors, self.entries))
            if not self.ops.is_valid(a)
            or a.hidden != ("cutHeight" in view and e["loc"]["z"] > view["cutHeight"])
        ]
        if bad:
            raise RuntimeError(("actor visibility", view["name"], len(bad), bad[:8]))
        return sum(not a.hidden for a in self.actors)

    def capture(self, views):
        for view in views:
            self.frame(view)
            yield 0.94 if view != views[0] else 2.45
            self.verify_visibility(view)
            name = view["name"]
            old = set(self.dir.glob(name + "*.png"))
            self.shot(self.dir, name)
            until = time.monotonic() + 25
            while time.monotonic() < until:
                yield 0.12
                photos = set(self.dir.glob(name + "*.png")) - old
                if not photos:
                    continue
                f = next(iter(photos))
                try:
                    with f.open("rb") as fp:
                        head = fp.read(24)
                        fp.seek(-12, 2)
                        if fp.read(8) != b"\x00\x00\x00\x00IEND":
                            continue
                except OSError:
                    continue
                save(
                    f.with_suffix(".json"),
                    dict(
                        view,
                        shown=self.verify_visibility(view),
                        origin=self.origin.to_tuple(),
                        n=len(self.actors),
                        width=int.from_bytes(head[16:20], "big"),
                        height=int.from_bytes(head[20:24], "big"),
                    ),
                )
                self.progress["last"] = f.name
                self.report()
                break
            else:
                raise RuntimeError("No photograph " + name)

    def report(self, **props):
        self.progress.update(props)
        save(self.base / "progress.json", self.progress)

    def tick(self, delta):
        if time.monotonic() < self.next:
            return
        try:
            self.guard()
            delay = next(self.work)
            self.next = time.monotonic() + delay
        except StopIteration:
            self.finish("done")
        except Exception:
            self.finish("error", traceback.format_exc())

    def finish(self, status, error=""):
        U.unregister_slate_post_tick_callback(self.handle)
        self.handle = None
        self.report(status=status, error=error)

    def start(self, work):
        assert self.handle is None
        self.progress = {}
        self.work = work
        self.next = 0
        self.report(status="started")
        self.handle = U.register_slate_post_tick_callback(self.tick)
        return "started"

    def actor(self, e):
        loc = self.origin + U.Vector(*verdict.xyz(e))
        rot = U.Rotator(*verdict.rpy(e))
        t = U.Transform()
        t.set_editor_property("translation", loc)
        t.set_editor_property("rotation", rot.quaternion())
        name = e["structure"]
        assert name.startswith("/Game/")
        if name not in self.cache:
            self.cache[name] = U.load_class(None, name)
        cls = self.cache[name]
        gs = U.get_default_object(G)
        method = U.SpawnActorScaleMethod.MULTIPLY_WITH_ROOT
        a = gs.call_method(
            "BeginDeferredActorSpawnFromClass",
            args=(
                self.world,
                cls,
                t,
                U.SpawnActorCollisionHandlingMethod.ALWAYS_SPAWN,
                None,
                method,
            ),
        )
        assert a and isinstance(a, U.PrimalStructure)
        self.actors.append(a)
        self.prime(a, e)
        gs.call_method("FinishSpawningActor", args=(a, t, method))
        assert self.ops.is_valid(a)
        return a

    def audit(self):
        import cq_atelier as at

        out = []
        for i, (e, q, a) in enumerate(zip(self.entries, self.unified, self.actors)):
            assert self.ops.is_valid(a), i
            live = scene.Test.actor_record(a, True)
            asset = e["skinId"] != 0
            wanted = at.number(e, self.state)
            parts = (
                self.state["lookup"][at._key(e, self.state["theme"]["tags"])]["parts"]
                if asset
                else []
            )
            expected = [p["mesh"] for p in parts]
            meshes = live["visibleMeshes"]
            colors = (list(e["colors"]) + [0] * 6)[:6]
            match = dict(
                actor=live["cl"] == e["structure"],
                visible=not a.hidden,
                position=math.dist(
                    live["location"],
                    (self.origin + U.Vector(*verdict.xyz(e))).to_tuple(),
                )
                < 0.05,
                angle=verdict.rotation_error(live["rotation"], verdict.rpy(e)) < 0.05,
                flipped=live["flip"] == e["bIsFlipped"],
                colors=(live["colors"] + [0] * 6)[:6] == colors,
                skin=(
                    live["skin"] == at.SKIN
                    and live["cosmeticId"] == at.SLOT
                    and live["cosmeticVariant"] == at.CID
                )
                if asset
                else live["skin"] == "None",
                vrt=live["skinStrings"] == q["skinData"]["stringParams"],
                model=not (Counter(expected) - Counter(meshes))
                if asset
                else bool(meshes),
            )
            out.append(
                dict(
                    index=i,
                    skinId=e["skinId"],
                    skinVariant=e["skinVariant"],
                    vrt=wanted,
                    expected=expected,
                    ok=match,
                    actual=live,
                )
            )
        counts = {k: sum(r["ok"][k] for r in out) for k in out[0]["ok"]}
        meta = dict(
            id=self.k,
            n=len(self.entries),
            actors=len(out),
            name=self.t["name"],
            skins=sum(bool(x["skinId"]) for x in out),
            origin=self.origin.to_tuple(),
            counts=counts,
        )
        save(self.archive / f"{self.k:02}.json", dict(meta=meta, entries=out))
        return meta

    def run(self, ids, extra=False):
        import cq_atelier as at

        plan = read(self.base / "angles.json")
        for k in ids:
            if self.actors:
                self.clear()
                yield 0.3
            self.select(k)
            self.report(
                phase="layout",
                k=k,
                placed=0,
                applied=0,
                meta=None,
                total=len(self.entries),
            )
            self.unified = at.convert(self.t, self.state)["entries"]
            shots = plan[f"{k:02}"]
            if extra:
                shots = [v for v in shots if v.get("extra")]
                assert shots
            self.frame(shots[0])
            for i, e in enumerate(self.unified):
                self.actor(e)
                if i % 96 == 95:
                    self.report(placed=i + 1)
                    yield 0
            self.report(phase="appearance", placed=len(self.actors))
            yield 0.3
            for i, (a, e) in enumerate(zip(self.actors, self.unified)):
                self.apply(a, e)
                if i % 80 == 79:
                    self.report(applied=i + 1)
                    yield 0
            self.report(applied=len(self.actors))
            yield 1.6
            meta = self.audit()
            self.report(phase="photo", meta=meta)
            yield from self.capture(shots)
            self.report(phase="complete", finished=k)

    def prime(self, a, e):
        a.is_flipped = e["bIsFlipped"]
        a.targeting_team = self.pawn.targeting_team

    def apply(self, a, e):
        import cq_atelier as at

        for i, c in enumerate(e["colors"]):
            if c:
                a.set_structure_color_value(i, c)
        if any(e["colors"]):
            a.using_structure_colors = True
        if e["skinId"]:
            assert (
                e["skin"] == at.SKIN
                and e["skinId"] == at.SLOT
                and e["skinVariant"] == at.CID
            )
            m = U.SkinNetMessageParams()
            m.string_params = e["skinData"]["stringParams"]
            applied = a.set_structure_skin(
                self.state["cdo"].get_class(), at.SLOT, at.CID
            )
            # Setting the series can clear the previous selection. Replay
            # the skin menu's message and persist this entry's VRT afterwards.
            if applied:
                a.skin_persistent_data = m
                a.multi_handle_skin_net_message("UpdateVariant", m)
        else:
            applied = None
        a.refresh_structure_colors()
        return applied


def setup(ops, world, base):
    import builtins
    import cq_atelier as at

    assert not hasattr(builtins, "cqLive")
    o = Set(ops, world, base)
    builtins.cqLive = o
    o.state = at.install(base / "atelier", check_meshes=True)
    o.studio()
    return o.state["summary"]


def teardown():
    import builtins
    import cq_atelier as at

    o = builtins.cqLive
    o.guard()
    assert o.handle is None
    o.pc.set_view_target_with_blend(o.pawn, 0)
    o.pawn.set_actor_hidden_in_game(False)
    o.clear()
    if o.ops.is_valid(o.cam):
        o.cam.destroy_actor()
    if hasattr(o, "deck") and o.ops.is_valid(o.deck):
        o.deck.destroy_actor()
    restored = at.restore(o.state) if hasattr(o, "state") else True
    del builtins.cqLive
    return restored
