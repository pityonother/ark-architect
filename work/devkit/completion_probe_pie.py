"""Record the actual completion UI and its lifetime in an owned 5.8 PIE.

Evaluated after FinishSequence. Do not edit game data, call StartAutoSkinning
or substitute a candidate that the game did not offer. The only selections
are normal clicks on visible, enabled buttons.
"""


class PickerProbe(FinishSequence):
    def position_player(self):
        self.record["method"] = "menu"
        self.record["observations"] = []
        Test.position_player(self)

    @staticmethod
    def box_entries(screen, field):
        box = screen.wc_get_property_value(field)
        return [box.get_child_at(i) for i in range(box.get_children_count())]

    def snapshot(self, event, force=True):
        screen = self.window("Skin")
        dialog = self.window("Complete")
        tools = [t for t in self.tools() if self.ops.is_valid(t)]
        live = next(
            (t for t in tools if path(t) == self.record.get("placedTemplate")), None
        )
        cursor = next((t for t in tools if t.is_preview_structure), None)
        snap = dict(
            owner=bool(T.has_placed_template(self.pc)),
            mode=int(cursor.wc_get_property_value("CurBuildMode")) if cursor else None,
            menu=path(screen),
            dialog=path(dialog),
            tool=path(live),
            busy=bool(live and live.is_auto_skinning),
            visits=[],
            slots=[],
        )
        if live:
            snap["visits"] = list(live.skinned_indices)
            snap["slots"] = [e.export_text() for e in live.skins_to_apply]
        if screen and screen.wc_get_property_value("HasLoadedSkins"):
            opts = [
                e
                for e in self.box_entries(screen, "AllSkinsBox")
                if "SkinHeader" not in e.get_class().get_name()
            ]
            names = [str(o.wc_get_property_value("SkinName")) for o in opts]
            snap.update(
                valid=bool(screen.wc_get_property_value("HasTemplateSkins")),
                missing=bool(screen.wc_get_property_value("TemplateHasUnownedSkins")),
                options=names,
                selected=[
                    str(o.wc_get_property_value("SkinName"))
                    for o in self.box_entries(screen, "SelectedSkinsBox")
                ],
                marked=[
                    name
                    for o, name in zip(opts, names)
                    if o.wc_get_property_value("IsSelected")
                ],
            )
        data = self.record["observations"]
        if not force and data and snap == data[-1]["state"]:
            return
        data.append(
            dict(t=round(time.monotonic() - self.start, 4), event=event, state=snap)
        )
        write(self.folder, "picker-%02d.json" % (self.stage + 1), data)
        return snap

    def inspect(self):
        super().inspect()
        if self.progress["done"] or self.step != self.next_stage:
            return
        self.action = 0
        self.snapshot("built")

    def next_stage(self):
        if self.record.get("accepted"):
            self.snapshot("automatic", False)
        return super().next_stage()

    def choose(self):
        if self.record.get("accepted"):
            return
        ui = self.window("Skin")
        dialog = self.window("Complete")
        if self.action in (0, 6):
            if not dialog:
                if self.action == 6 and self.ops.is_valid(self.preview):
                    mode = self.preview.wc_get_property_value("CurBuildMode")
                    allowed = list(
                        self.preview.wc_get_property_value("AllowedBuildModes")
                    )
                    if (
                        ui
                        or not T.has_placed_template(self.pc)
                        or self.record.get("reopened")
                    ):
                        return
                    if mode in (4, 5) and 6 in allowed:
                        steps = self.record.get("cycles", 0)
                        if steps >= len(allowed):
                            raise RuntimeError("Failed to cycle to Complete mode")
                        self.record["cycles"] = steps + 1
                        self.preview.call_method("CycleNextMode", args=())
                        self.snapshot("cycle")
                        return self.proceed(self.next_stage, 0.4)
                    if mode == 6 and 6 in allowed:
                        self.snapshot("click-complete-mode")
                        self.record["reopened"] = True
                        self.press()
                        return self.proceed(self.next_stage, 0.6)
                return
            self.snapshot("open" if self.action == 0 else "reopen")
            self.click(dialog, "SkinsButton")
            self.record["skinPicker"] = True
        else:
            if not ui or not ui.wc_get_property_value("HasLoadedSkins"):
                return
            state = self.snapshot(
                {
                    1: "initial",
                    2: "selected",
                    3: "repeat",
                    4: "removed",
                    5: "selected-again",
                    7: "after-reopen",
                    8: "before-accept",
                }[self.action]
            )
            if (
                state["missing"]
                or not state["valid"]
                or "Template Skins" not in state["options"]
            ):
                raise RuntimeError("No authorized Template Skins candidate")
            items = [
                e
                for e in self.box_entries(ui, "AllSkinsBox")
                if "SkinHeader" not in e.get_class().get_name()
                and str(e.wc_get_property_value("SkinName")) == "Template Skins"
            ]
            if len(items) != 1:
                raise RuntimeError("Unexpected number of template candidates")
            candidate = items[0]
            choices = self.box_entries(ui, "SelectedSkinsBox")
            if self.action in (1, 4, 7):
                if choices or candidate.wc_get_property_value("IsSelected"):
                    raise RuntimeError("Unexpected initial selection")
                self.click(candidate, "TheButton")
            elif self.action == 2:
                button = candidate.wc_get_property_value("TheButton")
                enabled = bool(
                    candidate.is_visible()
                    and button.is_visible()
                    and button.get_is_this_and_parents_enabled()
                )
                self.record["secondClickEnabled"] = enabled
                if enabled:
                    self.click(candidate, "TheButton")
            elif self.action == 3:
                if len(choices) != 1:
                    raise RuntimeError("Repeated selection changed candidate count")
                self.click(choices[0], "TheButton")
            elif self.action == 5:
                self.click(ui, "CloseButton")
                self.snapshot("cancelled")
            elif self.action == 8:
                if state["selected"] != ["Template Skins"]:
                    raise RuntimeError("Unexpected final selection")
                self.record.update(selected=True, accepted=True)
                self.click(ui, "AcceptButton")
                self.snapshot("accepted")
                self.status("applying", "正在记录完工后各批候选和模板生命周期")
                return self.proceed(self.next_stage, 0.015)
        self.action += 1
        return self.proceed(self.next_stage, 0.48)

    def advance(self):
        self.snapshot("settled")
        super().advance()


def begin_probe(ops, folder, diagnostic=False):
    if diagnostic or hasattr(builtins, MARKER):
        raise RuntimeError("已有测试或选择了诊断模式")
    t = PickerProbe(ops, folder, False)
    if (
        len(t.plans) != 1
        or not (0 < len(t.plans[0]["ids"]) <= 100)
        or t.req["how"] != ["menu"]
        or t.req.get("ledge")
    ):
        raise RuntimeError("仅对小型单锤完工试件采样")
    t.handle = U.register_slate_post_tick_callback(t.tick)
    setattr(builtins, MARKER, t)
    return dict(pid=os.getpid(), world=path(t.world), count=len(t.plans))
