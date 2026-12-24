"""Network controls for an isolated TestMapArea in the local DevKit.

Evaluated after verdict, scene, finish_sequence and unified_hammer.
Listen: host builds; client observes. Standalone: repeat the identical native input.
No grants of cosmetic access or edits to structures.
"""


class ListenTrial(UnifiedTrial):
    def check_world(self):
        if self.ops.STATE.get("pie", {}).get("mode") != "listen2":
            raise RuntimeError("需要本工具启动的本机双人场景")
        if (
            not self.world
            or not self.ops.is_valid(self.world)
            or self.ed.get_game_world() != self.world
            or "/UEDPIE_0_TestMapArea." not in path(self.world)
            or not self.pc
            or not self.pc.has_authority()
            or not self.pc.is_local_controller()
            or not self.pawn
            or not self.pawn.is_locally_controlled()
            or self.pace != "stock"
        ):
            raise RuntimeError("未确认本机测试主机的角色和原速场景")
        if any(
            o.disable_structure_placement_collision
            for o in (G.get_game_mode(self.world), G.get_game_state(self.world))
        ):
            raise RuntimeError("场景不是默认碰撞")
        if not getattr(self, "peer", None):
            pair = self.ops.pie_pair()
            assert (
                pair.server == self.world
                and pair.owner == self.pawn
                and pair.client != self.world
            )
            assert (
                "TestMapArea." in path(pair.client)
                and not self.ops.player(pair.client).has_authority()
            )
            self.peer = pair.client
        if not self.ops.is_valid(self.peer):
            raise RuntimeError("未能观察到第二个世界")

    def position_player(self):
        super().position_player()
        self.record.update(templateClicks=0, acceptClicks=0)
        self.payload.update(observer=path(self.peer), network="listen2")

    def click(self, ui, key):
        if key in ("TheButton", "AcceptButton"):
            field = "templateClicks" if key == "TheButton" else "acceptClicks"
            self.record[field] += 1
            if self.record[field] != 1:
                raise RuntimeError("不能二次确认")
        return super().click(ui, key)

    def advance(self):
        if not hasattr(self, "observing"):
            self.observing = time.monotonic()
        objects = [
            a
            for a in G.get_all_actors_of_class(self.peer, U.PrimalStructure)
            if not isinstance(a, T)
        ]
        rows = [self.actor_record(a, True) for a in objects]
        q = compare(self.rows, self.base, rows, self.plan["ids"])
        if time.monotonic() - self.observing < 8:
            return
        self.record["observerComparison"] = q
        write(self.folder, "observer.json", rows)
        super().advance()


class SoloTrial(ListenTrial):
    def check_world(self):
        Test.check_world(self)
        if self.pace != "stock":
            raise ValueError("单机对照使用原速")

    def position_player(self):
        UnifiedTrial.position_player(self)
        self.record.update(templateClicks=0, acceptClicks=0)
        self.payload.update(network="standalone")

    def advance(self):
        UnifiedTrial.advance(self)


def launch_listen(ops, folder, model, offset=(0, 0), standalone=False):
    if hasattr(builtins, MARKER):
        raise RuntimeError("测试未结束")
    model = _model(model)
    if len(model["entries"]) != 12 or not all(
        e["structure"].endswith("/Floor_Stone.Floor_Stone_C") for e in model["entries"]
    ):
        raise ValueError("只接受固定 12 石地基对照组")
    folder.mkdir(exist_ok=False)
    write(
        folder,
        "job.json",
        dict(
            id=folder.name,
            labSpeed="stock",
            parts=[dict(template=model, ids=list(range(12)))],
            ledge=False,
            snapTest=False,
        ),
    )
    trial = (SoloTrial if standalone else ListenTrial)(ops, folder, tuple(offset), True)
    trial.photo = None
    trial.handle = U.register_slate_post_tick_callback(trial.tick)
    setattr(builtins, MARKER, trial)
    return dict(
        world=path(trial.world),
        observer=None if standalone else path(trial.peer),
        pid=os.getpid(),
    )
