"""Private PIE only. Evaluated after the normal Rose study modules.

The active files are imported, compressed, reloaded and uploaded by scene.Test.
The goal table tells the pawn what *physical* items to supply and the observer
what should have been built. Never substitute it into a template or an actor.
"""


class FinishRoute(SupplyTrial):
    def position_player(self):
        self.target = self.req["targets"][self.stage]
        if len(self.target) != self.expected:
            raise ValueError("待核对的实际构件数不符")
        self.cart = collections.Counter(
            item_class(U.load_class(None, x["structure"])) for x in self.target
        )
        if None in self.cart:
            raise ValueError("物品类缺失")
        super().position_player()

    def observe_view(self):
        player = self.pawn.get_actor_location().to_tuple()
        rot = self.pc.get_control_rotation().to_tuple()
        ok = {}
        for up, file in enumerate(self.mapping):
            i = self.plan["ids"][file]
            if i in (1563, 1564, 1565, 1566, 1678, 1679, 1680, 1681):
                ok[i] = bool(
                    self.tool.can_build_template_entry(
                        self.pc, up, False, True, True, False
                    )
                )
        self.record.setdefault("viewChecks", []).append(
            dict(player=player, view=rot, eligible=ok)
        )

    def inspect_caps(self):
        """Read the native snap results once, after the bare roof is complete."""
        tool = self.tool
        actors = tool.built_structures
        names = {
            actors[key].get_name(): self.plan["ids"][self.mapping[key]]
            for key in tool.built_indices
            if key in actors
        }
        found = {}
        for key, index in enumerate(self.mapping):
            ident = self.plan["ids"][index]
            if ident not in (1517, 1519, 1632, 1634):
                continue
            entry = tool.template_data.entries[key]
            probe = U.PlacementData()
            pos = tool.get_actor_location() + entry.loc
            probe.template_structure, probe.template_index = tool, key
            probe.adjusted_location, probe.adjusted_rotation = pos, entry.rot
            code, data = U.get_default_object(entry.structure).is_allowed_to_build(
                self.pc, pos, entry.rot, probe, False, U.Rotator(), True, True, None
            )
            parent = data.parent_structure
            found[ident] = dict(
                snapped=bool(data.snapped),
                code=code,
                eligible=bool(
                    tool.can_build_template_entry(
                        self.pc, key, False, True, True, False
                    )
                ),
                parent=names.get(parent.get_name()) if parent else None,
                parentClass=path(parent.get_class()) if parent else None,
                parentPoint=int(data.their_snap_to_index),
                childPoint=int(data.my_snap_to_index),
            )
        self.record["capSupport"] = dict(at=len(names), hits=found)
        write(self.folder, "cap-support.json", self.record["capSupport"])

    def trigger(self):
        mode = self.req["tiers"][self.stage][self.index]
        p = self.preview
        if p.wc_get_property_value("CurBuildMode") != 4 or mode not in (0, 2):
            raise ValueError("未进入正常建造模式")
        for _ in range((mode - p.setting_build_type) % 3):
            p.call_method("HandleLeftKeyHold", args=())
        if p.setting_build_type != mode:
            raise ValueError("切换材料档位失败")
        if self.index == 1 and self.stage == 0 and self.req.get("look"):
            if not self.record.get("viewChecks"):
                self.observe_view()
                self.pc.set_control_rotation(U.Rotator(0, *self.req["look"]))
                # The camera used by the placement trace updates on a later frame.
                return self.proceed(self.trigger, 0.5)
            if len(self.record["viewChecks"]) == 1:
                self.observe_view()
        if self.stage == 1 and self.index == 1 and "capSupport" not in self.record:
            self.inspect_caps()
        super().trigger()

    def inspect(self):
        self.rows = self.target
        super().inspect()
        if self.progress["done"] or self.step != self.next_stage:
            return
        # Synchronous read in the editor, before confirmation. Do not call the
        # native base implementation directly: it misses the Blueprint override.
        actors = {a.get_name(): a for a in self.structures()}
        records = {}
        for i, name, *_ in self.record["comparison"]["pairs"]:
            actor = actors[name]
            if (
                actor.structure_skin_class
                or actor.targeting_team != self.pawn.targeting_team
            ):
                raise ValueError("预期本批为尚未套皮肤的本地构件")
            records[i] = dict(
                actor=name,
                structure=path(actor.get_class()),
                eligible={
                    k: bool(s.call_method("IsValidStructureSkinTarget", args=(actor,)))
                    for k, s in self.defaults.items()
                },
            )
        write(self.folder, "valid-%02d.json" % (self.stage + 1), records)

    def choose(self):
        screen = self.window("Skin")
        if (
            not self.record.get("available")
            and screen
            and screen.wc_get_property_value("HasLoadedSkins")
        ):
            box = screen.wc_get_property_value("AllSkinsBox")
            entries = [box.get_child_at(i) for i in range(box.get_children_count())]
            self.record["available"] = [
                str(e.wc_get_property_value("SkinName"))
                for e in entries
                if "SkinHeader" not in e.get_class().get_name()
            ]
            inv = self.pawn.get_editor_property("MyInventoryComponent")
            self.record["customItemCount"] = len(inv.all_custom_cosmetic_items)
            self.record["missingSkinRights"] = bool(
                screen.wc_get_property_value("TemplateHasUnownedSkins")
            )
        return super().choose()


def launch_finish(ops, folder, digest):
    if hasattr(builtins, MARKER):
        raise RuntimeError("已有试验")
    job = json.loads((Path(folder) / "job.json").read_text("utf-8-sig"))
    if (
        signature(job) != digest
        or job.get("ledge")
        or job["how"] != ["menu"] * len(job["parts"])
        or any(setting for batches in job["waves"] for setting, _ in batches)
        or [len(p["ids"]) for p in job["parts"]] not in ([1898, 250], [18])
    ):
        raise ValueError("仅限主机核对过的两锤实验和独立小样")
    trial = FinishRoute(ops, folder, False)
    skins = {
        row["skinVariant"]: row["skin"]
        for goal in job["targets"]
        for row in goal
        if row["skinId"] == 1375642
        and row["skin"].startswith("/DollhouseDeluxe/Blueprints/")
    }
    if set(skins) != {48115, 48117, 48119, 48121}:
        raise ValueError("四系列定义不全")
    trial.defaults = {
        i: U.get_default_object(U.load_class(None, cls)) for i, cls in skins.items()
    }
    trial.handle = U.register_slate_post_tick_callback(trial.tick)
    setattr(builtins, MARKER, trial)
    return dict(pid=os.getpid(), world=path(trial.world), count=len(trial.plans))
