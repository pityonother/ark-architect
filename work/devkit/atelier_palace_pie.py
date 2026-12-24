"""Evaluated after the stock RoseTrial modules inside a dedicated TestMapArea."""


class PalaceTrial(RoseTrial):
    def position_player(self):
        if self.record["invalidSkins"]:
            raise ValueError("模板带有未就绪的皮肤，停止施工")
        self.record.update(templateClicks=0, acceptClicks=0)
        super().position_player()

    def trigger(self):
        p = self.preview
        if not p.setting_auto_build_use_paint:
            p.call_method("HandleRightKeyPress", args=())
        super().trigger()
        self.record["flags"] = dict(
            build=bool(p.setting_auto_build_all),
            apply=bool(p.setting_auto_build_apply_variant),
            paint=bool(p.setting_auto_build_use_paint),
        )

    def click(self, ui, key):
        if key in ("TheButton", "AcceptButton"):
            name = "templateClicks" if key == "TheButton" else "acceptClicks"
            if self.record[name]:
                raise RuntimeError("不能重复选择或确认")
            self.record[name] += 1
        return super().click(ui, key)

    def choose(self):
        if self.record.get("skinPicker") and "menu" not in self.record:
            screen = self.window("Skin")
            if screen and screen.wc_get_property_value("HasLoadedSkins"):
                prop = screen.wc_get_property_value
                self.record["menu"] = dict(
                    hasTemplate=bool(prop("HasTemplateSkins")),
                    unowned=bool(prop("TemplateHasUnownedSkins")),
                )
        return super().choose()

    def advance(self):
        if self.stage + 1 == len(self.plans):
            write(
                self.folder,
                "full-final.json",
                [self.actor_record(a, True) for a in self.structures()],
            )
        super().advance()


def launch_palace(ops, folder, digest):
    if hasattr(builtins, MARKER):
        raise RuntimeError("已有活动任务")
    job = json.loads((folder / "job.json").read_text("utf8"))
    assert signature(job) == digest and job["fingerprint"] == STOCK
    assert job["snapTest"] and not job["ledge"] and job["how"] == ["menu", "menu"]
    assert job["useExactItem"] and len(job["parts"]) == 2
    skin_rows = [
        e for p in job["parts"] for e in p["template"]["entries"] if e["skin"] != "None"
    ]
    assert len(skin_rows) == 1947 and all(
        (e["skinId"], e["skinVariant"], e["skin"])
        == (2, 7301, "/ArchitectAtelier/Structure_Atelier.Structure_Atelier_C")
        for e in skin_rows
    )
    trial = PalaceTrial(ops, folder, False)
    trial.handle = U.register_slate_post_tick_callback(trial.tick)
    setattr(builtins, MARKER, trial)
    return dict(pid=os.getpid(), world=path(trial.world), count=trial.payload["total"])
