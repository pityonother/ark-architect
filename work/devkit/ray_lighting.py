"""Day and dusk photographs of a completed White Ray in the owned TestMapArea.

In the dedicated PIE Python session, after the last hammer has passed:

    import ray_lighting
    RESULT = ray_lighting.start(builtins.rayTrial, views, lights)

Watch native/progress.json until status becomes "done" or "error". Temporary
lighting, backdrop, camera and player visibility are restored either way.
An optional retake uses a fresh out_name and leaves the first audit intact.
The photographs are a lighting study. The extra lights are never part of a
structure, a save, the source template or a persistent cosmetic.
"""

import builtins
from copy import copy
import math
import re
import traceback

import unreal as U

import cq_set
import manta_studio as ms


G = U.GameplayStatics
COLORS = {"gold": (1.0, 0.415, 0.115), "aqua": (0.035, 0.63, 1.0)}


def _number(x, lo, hi):
    n = float(x)
    if not math.isfinite(n) or not lo <= n <= hi:
        raise ValueError(("White Ray photography number out of range", x, lo, hi))
    return n


def _shots(views):
    result = []
    names = set()
    for v in views:
        name = v["name"]
        if (
            "cutHeight" in v
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,48}", name)
            or name.casefold() in names
        ):
            raise ValueError(("Use unique, uncut camera views", name))
        names.add(name.casefold())
        point = [[_number(c, -60000, 60000) for c in v[k]] for k in ("eye", "aim")]
        if any(len(p) != 3 for p in point) or math.dist(*point) < 1:
            raise ValueError(("Invalid view", name))
        result.append(
            dict(
                name=name,
                caption=v.get("caption", name),
                eye=point[0],
                aim=point[1],
                fov=_number(v["fov"], 10, 135),
            )
        )
    if not result:
        raise ValueError("Missing White Ray camera views")
    return result


def _pool(lights):
    """Thin tightly clustered lights while covering both wings and the bridge."""
    candidates = []
    for i, row in enumerate(lights):
        kind = row.get("kind", "gold")
        if kind not in COLORS:
            raise ValueError(("Unknown lamp type", kind))
        p = [_number(row[k], -18000, 18000) for k in "xyz"]
        candidates.append(
            dict(
                index=i,
                kind=kind,
                p=p,
                power=_number(row.get("power", 1), 0, 20),
                radius=_number(
                    row.get("radius", 610 if kind == "gold" else 850), 70, 2800
                ),
            )
        )
    # Farthest-point sampling keeps a dense ring of decorative filigree from
    # taking the entire light budget before the tips and tail can be lit.
    keep = []
    pending = [(r, math.inf) for r in candidates if r["power"]]
    while pending and len(keep) < 48:
        lamp, _ = max(
            pending, key=lambda p: (p[1] * p[0]["power"] ** 0.3, p[0]["power"])
        )
        keep.append(lamp)
        next_group = []
        for r, old in pending:
            d = math.dist(lamp["p"], r["p"])
            near = min(r["radius"], lamp["radius"]) * (
                0.4 if r["kind"] == lamp["kind"] else 0.22
            )
            if d > max(65, near):
                next_group.append((r, min(old, d)))
        pending = next_group
    return keep


class TideCamera(ms.RayPhotographer):
    """Uses only a live hammer trial. This path never spawns a building actor."""

    def _light(self, actor, cls):
        c = actor.get_component_by_class(cls)
        if not c:
            raise ValueError(("Missing light component", actor.get_name()))
        mobility = c.get_editor_property("mobility")
        intensity = float(c.get_editor_property("intensity"))
        self._undo.append((c.set_mobility, (mobility,)))
        self._undo.append((c.set_intensity, (intensity,)))
        c.set_mobility(U.ComponentMobility.MOVABLE)
        return c, intensity

    def studio(self):
        # Only the empty test map's freestanding checker plane and props are
        # replaced by a photographic backdrop. Never touch installed structures
        # or their attached meshes. The backdrop has no collision.
        for a in G.get_all_actors_of_class(self.world, U.StaticMeshActor):
            if (
                a.get_world() == self.world
                and not a.hidden
                and not isinstance(a, U.PrimalStructure)
                and not a.get_attach_parent_actor()
                and not a.get_owner()
            ):
                self._undo.append((a.set_actor_hidden_in_game, (False,)))
                a.set_actor_hidden_in_game(True)
        deck = self.ops.spawn(
            self.world,
            "/Script/Engine.StaticMeshActor",
            U.Vector(self.origin.x, self.origin.y, self.origin.z - 0.3),
        )
        self._spawned.append(deck)
        c = deck.static_mesh_component
        c.set_mobility(U.ComponentMobility.MOVABLE)
        c.set_collision_enabled(U.CollisionEnabled.NO_COLLISION)
        c.set_static_mesh(U.load_object(None, "/Engine/BasicShapes/Plane.Plane"))
        deck.set_actor_scale3d(U.Vector(3200, 3200, 1))
        material = U.load_object(
            None, "/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"
        )
        self.floor = c.create_dynamic_material_instance(0, material)

        suns = list(G.get_all_actors_of_class(self.world, U.DirectionalLight))
        self.sun = suns[0]
        self.key, _ = self._light(self.sun, U.DirectionalLightComponent)
        self._undo.append(
            (self.sun.set_actor_rotation, (self.sun.get_actor_rotation(), True))
        )
        self._undo.append((self.key.set_light_color, (self.key.get_light_color(),)))
        self.fill = [self._light(a, U.DirectionalLightComponent) for a in suns[1:]]
        self.sky = [
            self._light(a, U.SkyLightComponent)
            for a in G.get_all_actors_of_class(self.world, U.SkyLight)
        ]
        self.practicals = []
        for row in self.lamps:
            actor = self.ops.spawn(
                self.world,
                "/Script/Engine.PointLight",
                self.origin + U.Vector(*row["p"]),
            )
            self._spawned.append(actor)
            c = actor.get_component_by_class(U.PointLightComponent)
            c.set_mobility(U.ComponentMobility.MOVABLE)
            c.set_intensity(0)
            c.set_cast_shadows(False)
            c.set_light_color(U.LinearColor(*COLORS[row["kind"]], 1))
            c.set_use_inverse_squared_falloff(True)
            c.set_intensity_units(U.LightUnits.CANDELAS)
            c.set_attenuation_radius(row["radius"])
            c.set_source_radius(12)
            c.set_specular_scale(0.38)
            self.practicals.append((c, row))
        # A single diffused bounce for the covered spaces. Keep specular off
        # to prevent the photographic light reflecting in the cabin windows.
        self.bounce = self.ops.spawn(
            self.world, "/Script/Engine.PointLight", self.origin
        )
        self._spawned.append(self.bounce)
        b = self.bounce.get_component_by_class(U.PointLightComponent)
        b.set_mobility(U.ComponentMobility.MOVABLE)
        b.set_intensity(0)
        b.set_cast_shadows(False)
        b.set_use_inverse_squared_falloff(True)
        b.set_intensity_units(U.LightUnits.CANDELAS)
        b.set_attenuation_radius(1470)
        b.set_source_radius(105)
        b.set_specular_scale(0)
        self.soft = b

    def _grade(self, ev):
        # Per-camera manual EV keeps the night from adapting into daylight,
        # without changing project settings, the player or global CVars.
        pp = self.lens.get_editor_property("post_process_settings")
        for k, v in (
            ("auto_exposure_method", U.AutoExposureMethod.AEM_MANUAL),
            ("auto_exposure_apply_physical_camera_exposure", False),
            ("auto_exposure_bias", ev),
            ("motion_blur_amount", 0.0),
            ("vignette_intensity", 0.29 if self.night else 0.18),
            ("bloom_intensity", 0.23 if self.night else 0.035),
            ("bloom_threshold", 0.92 if self.night else 1.4),
        ):
            pp.set_editor_property("override_" + k, True)
            pp.set_editor_property(k, v)
        self.lens.set_editor_property("post_process_settings", pp)
        self.lens.set_editor_property("post_process_blend_weight", 1.0)

    def _set_time(self, night):
        self.night = night
        self.key.set_intensity(2.25 if night else 4.65)
        self.key.set_light_color(
            U.LinearColor(0.155, 0.385, 1.0, 1)
            if night
            else U.LinearColor(1, 0.945, 0.87, 1)
        )
        for c, x in self.fill:
            c.set_intensity(x * (0.05 if night else 0.85))
        for c, x in self.sky:
            c.set_intensity(x * (0.38 if night else 1.2))
        self.floor.set_vector_parameter_value(
            "Color",
            U.LinearColor(0.042, 0.088, 0.175, 1)
            if night
            else U.LinearColor(0.028, 0.069, 0.103, 1),
        )
        for c, row in self.practicals:
            energy = 10.0 if row["kind"] == "gold" else 13.0
            c.set_intensity(energy * row["power"] * self.gain * (1 if night else 0.06))

    def frame(self, view):
        # Keep the location, aim and lens identical between paired images.
        # Daylight is a soft three-quarter key, moonlight a grazing backlight.
        super().frame(view)
        if self.night:
            yaw = self.cam.get_actor_rotation().yaw
            self.sun.set_actor_rotation(U.Rotator(0, -41, yaw + 58), True)
        interior = view["name"] in (
            "silk",
            "bed",
            "star",
            "glass",
            "lotus",
            "floor",
            "entry",
            "belly",
            "deck",
            "west",
            "walk",
            "galleryeast",
            "gallerywest",
        )
        self.soft.set_intensity(0)
        if interior and getattr(self, "bounce_enabled", True):
            p = [(a + b) / 2 for a, b in zip(view["eye"], view["aim"])]
            p[2] = 640 if view["name"] == "belly" else 1435
            self.bounce.set_actor_location(self.origin + U.Vector(*p), False, True)
            self.soft.set_light_color(
                U.LinearColor(0.40, 0.65, 1, 1)
                if self.night
                else U.LinearColor(1, 0.95, 0.88, 1)
            )
            self.soft.set_intensity(10 if self.night else 25)
        self._grade(
            (self.night_ev if self.night else self.day_ev) + (0.72 if interior else 0)
        )

    def sequence(self, views):
        for night in (False, True):
            self._set_time(night)
            self.dir = self.base / ("night" if night else "photos")
            self.dir.mkdir(exist_ok=True)
            self.report(phase="night" if night else "day", last=None)
            yield from self.capture(views)
        self.verify_visibility({})

    def restore(self):
        """Idempotent cleanup, including setup failures before the first tick."""
        if self.restored:
            return []
        errors = []

        def run(fn, *args):
            try:
                fn(*args)
            except Exception as e:
                errors.append(str(e))

        if self.ops.is_valid(self.world):
            run(self.pc.set_view_target_with_blend, self.return_target, 0)
            for fn, args in reversed(self._undo):
                run(fn, *args)
            actors = [getattr(self, "cam", None), *self._spawned]
            for a in reversed(actors):
                if a and self.ops.is_valid(a) and a.get_world() == self.world:
                    run(a.destroy_actor)
        self.restored = not errors
        return errors

    def finish(self, status, error=""):
        issues = self.restore()
        if issues:
            status = "error"
            error += "\nCleanup: " + " | ".join(issues)
        self.progress["restored"] = self.restored
        super().finish(status, error)


def start(
    trial, views, lights, *, out_name="native", day_ev=-0.22, night_ev=0, gain=1, bounce=True
):
    """Start one paired capture and return immediately. Offsets in UE centimetres."""
    trial.check_world()
    if (
        getattr(builtins, "rayTrial", None) is not trial
        or not trial.progress["done"]
        or trial.progress["phase"] != "complete"
        or trial.progress["built"] != trial.progress["total"]
        or getattr(getattr(builtins, "rayStudio", None), "handle", None) is not None
        or not re.fullmatch(r"[A-Za-z0-9_-]{1,48}", out_name)
    ):
        raise RuntimeError(
            "Expected a completed White Ray hammer trial and an idle camera"
        )
    shots = _shots(views)
    o = TideCamera.__new__(TideCamera)
    o.bounce_enabled = bool(bounce)
    o.restored = False
    o._undo, o._spawned = [], []
    o.ops, o.world, o.pc = trial.ops, trial.world, trial.pc
    # Test.setup() explicitly gives the pawn the camera before every hammer.
    # Some editor versions expose SetViewTargetWithBlend but no getter.
    o.return_target = getattr(trial.pc, "get_view_target", lambda: None)() or trial.pawn
    o.day_ev = _number(day_ev, -5, 5)
    o.night_ev = _number(night_ev, -5, 5)
    o.gain = _number(gain, 0, 10)
    o.lamps = _pool(lights)
    framed = copy(trial)
    framed.base = trial.completed[0]["origin"]
    out = trial.folder / out_name
    out.mkdir(exist_ok=False)
    for obj in [*trial.tools(), trial.pawn, trial.pawn.current_weapon]:
        if obj and o.ops.is_valid(obj):
            o._undo.append((obj.set_actor_hidden_in_game, (bool(obj.hidden),)))
    try:
        meta = o.native(framed, out)
        o.verify_visibility({})
        if meta["n"] != trial.progress["total"]:
            raise RuntimeError("Incomplete actor audit")
        cq_set.save(
            out / "lighting.json",
            dict(
                views=shots,
                origin=meta["origin"],
                dayEv=o.day_ev,
                nightEv=o.night_ev,
                gain=o.gain,
                lamps=o.lamps,
                temporary=True,
                geometry="completed hammer trial",
            ),
        )
        builtins.rayStudio = o
        o.start(o.sequence(shots))
    except Exception:
        failure = traceback.format_exc()
        errors = o.restore()
        cq_set.save(
            out / "progress.json",
            dict(status="error", error=failure, restored=o.restored, cleanup=errors),
        )
        raise
    return dict(status="started", views=len(shots), lights=len(o.lamps), audit=meta)


def stop():
    """Cancel a running shot in this PIE before the ordinary theme restore."""
    o = getattr(builtins, "rayStudio", None)
    if not o or not isinstance(o, TideCamera):
        return dict(active=False)
    if o.handle is not None:
        o.finish("cancelled")
    errors = o.restore()
    return dict(active=False, restored=o.restored, issues=errors)
