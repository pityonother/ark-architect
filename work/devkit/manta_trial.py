"""Execute after the inherited hammer trial classes in the dedicated 5.8 session."""


# ruff: noqa: F821 -- launch_ray shares the execution namespace of the parent trials.
class RayTrial(PalaceTrial):
    def position_player(self):
        assert not self.record["invalidSkins"], self.record["invalidSkins"]
        self.method = self.req["how"][0]
        self.apply_while_building = self.method == "build"
        self.deferred = {}
        self.full_cart = self.cart.copy()
        self.record.update(templateClicks=0, acceptClicks=0, method=self.method)
        Test.position_player(self)

    def inspect(self):
        # Keep the hammer's own mapping even if it finishes or a pose differs.
        if self.ops.is_valid(self.tool):
            actors = self.tool.built_structures
            self.names = {
                self.plan["ids"][self.mapping[k]]: actors[k].get_name()
                for k in list(self.tool.built_indices)
                if k in actors and actors[k]
            }
            write(self.folder, "names.json", self.names)
        super().inspect()

    def explain(self, i):
        # Use a single copy of the upload array, rather than copying every
        # engine row on every failed placement.
        if not hasattr(self, "entries_cache"):
            self.entries_cache = list(self.tool.template_data.entries)
        e = self.entries_cache[i]
        target = self.tool.get_actor_location() + e.loc
        data = U.PlacementData()
        data.template_structure, data.template_index = self.tool, i
        data.adjusted_location, data.adjusted_rotation = target, e.rot
        r, hit = U.get_default_object(e.structure).is_allowed_to_build(
            self.pc, target, e.rot, data, False, U.Rotator(), True, True, None
        )
        return dict(
            index=self.plan["ids"][self.mapping[i]],
            gameIndex=i,
            code=r,
            snap=bool(hit.snapped),
            parent=path(hit.parent_structure),
        )


def launch_ray(ops, folder, source, method, ids=None):
    assert method in ("build", "menu") and not hasattr(builtins, MARKER)
    folder.mkdir(parents=True, exist_ok=False)
    t = json.loads(source.read_text("utf-8-sig"))
    if ids is None:
        ids = list(range(len(t["entries"])))
    assert len(set(ids)) == len(ids)
    t["entries"] = [t["entries"][i] for i in ids]
    assert len(t["entries"]) <= 2000 and all(
        (e["skinId"], e["skinVariant"]) == (2, 7301) for e in t["entries"]
    )
    job = dict(
        id=folder.name,
        parts=[dict(ids=ids, template=t)],
        labSpeed="quick",
        how=[method],
        useExactItem=True,
        ledge=False,
    )
    write(folder, "job.json", job)
    o = RayTrial(ops, folder, False)
    o.handle = U.register_slate_post_tick_callback(o.tick)
    setattr(builtins, MARKER, o)
    builtins.rayTrial = o
    return dict(n=len(ids), method=method)
