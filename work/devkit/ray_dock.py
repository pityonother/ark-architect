"""Stock hammer tests for the snapped White Ray, executed only by ray_run.py in owned PIE."""


# ruff: noqa: F821
class DockTrial(RayTrial):
    def trigger(self):
        # The original eye line intersects a footing. Step off that row after
        # the hammer confirms its anchor, before pressing auto-build.
        if not self.presses and self.plan.get("clearStand"):
            off = self.plan["clearStand"]
            dest = U.Vector(*self.base) + U.Vector(*off)
            self.pawn.set_actor_location(dest, False, True)
            self.pc.set_control_rotation(
                U.MathLibrary.find_look_at_rotation(
                    dest, U.Vector(*self.base) + U.Vector(0, 0, 700)
                )
            )
            self.record["clearStand"] = off
            self.plan.pop("clearStand")
            return self.proceed(self.trigger, 0.5)
        super().trigger()

    def position_player(self):
        if self.record["invalidSkins"]:
            raise ValueError(self.record["invalidSkins"])
        self.method = self.req["how"][self.stage]
        self.apply_while_building = self.method == "build"
        self.deferred = {}
        self.full_cart = self.cart.copy()
        self.record.update(templateClicks=0, acceptClicks=0, method=self.method)
        self.__dict__.pop("entries_cache", None)
        if not self.stage:
            return Test.position_player(self)
        delta = self.plan["offset"]
        base = self.completed[0]["origin"]
        self.origin = tuple(a + b for a, b in zip(base, delta))
        self.record.update(lateralTrial=52, plannedDelta=delta, poses=[])
        self.poses = iter(self.plan["poses"])
        self.move_to_seam()

    def move_to_seam(self):
        try:
            x, y, z, pitch, yaw = next(self.poses)
        except StopIteration:
            raise RuntimeError("未取得对位吸附，预览已停止")
        base = self.completed[0]["origin"]
        self.record["poses"].append(dict(at=[x, y, z, pitch, yaw]))
        self.pawn.set_actor_location(U.Vector(base[0] + x, base[1] + y, z), False, True)
        self.pc.set_control_rotation(U.Rotator(0, pitch, yaw))

    def place(self):
        p = self.preview
        if (
            self.stage
            and p.are_assets_loaded
            and not T.has_placed_template(self.pc)
            and not p.placement_requested
            and p.wc_get_property_value("CurBuildMode") == 3
        ):
            pt, rot = p.get_actor_location(), p.get_actor_rotation()
            r, data = p.is_allowed_to_build(
                self.pc,
                pt,
                rot,
                U.PlacementData(),
                False,
                self.pc.get_control_rotation(),
                False,
                False,
                None,
            )
            err = math.dist(pt.to_tuple(), self.origin)
            self.record["poses"][-1].update(
                code=r,
                error=err,
                snap=bool(data.snapped),
                delta=[round(a - b, 2) for a, b in zip(pt.to_tuple(), self.origin)],
                rot=rot.to_tuple(),
                parent=path(data.parent_structure),
            )
            if (
                r != 1
                or not data.snapped
                or err > 0.08
                or any(abs(d) > 0.01 for d in rot.to_tuple())
            ):
                self.move_to_seam()
                return self.proceed(self.place, 0.43)
        super().place()

    def inspect(self):
        super().inspect()
        if not hasattr(self, "all_names"):
            self.all_names = {}
        self.all_names.update(
            {i: name for i, name, *_ in self.record["comparison"]["pairs"]}
        )
        write(self.folder, "names.json", self.all_names)


def start_dock(ops, folder):
    assert not hasattr(builtins, MARKER) and not hasattr(builtins, "rayTrial")
    trial = DockTrial(ops, folder, False)
    trial.handle = U.register_slate_post_tick_callback(trial.tick)
    setattr(builtins, MARKER, trial)
    builtins.rayTrial = trial
    return dict(total=trial.progress["total"], stages=len(trial.plans))
