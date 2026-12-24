"""Evaluated after cosmetic_trial.py by the worker in a finished, isolated trial.

These two independent reads are an actor/mesh snapshot and the parameter
sample the normal save routine would see. Neither edits the actors or saves
a template in the player's directory.
"""


def capture_finish(ops, folder):
    folder = Path(folder)
    job, scene = read(folder / "job.json"), read(folder / "scene.json")
    if (
        scene["state"] != "complete"
        or scene["diagnostic"]
        or not scene["defaultCollision"]
        or job["id"] != scene["job"]
        or folder.name != job["id"]
    ):
        raise ValueError("不是已完成的独立原版选肤测试")
    world = U.get_editor_subsystem(U.UnrealEditorSubsystem).get_game_world()
    if (
        not world
        or world.get_path_name() != "/Game/Maps/UEDPIE_0_TestMapArea.TestMapArea"
    ):
        raise RuntimeError("需要当前测试地图")
    pc, pawn = G.get_player_controller(world, 0), G.get_player_pawn(world, 0)
    if (
        ops.STATE.get("pie", {}).get("mode") != "standalone"
        or not pawn
        or not pc
        or not pc.has_authority()
        or T.has_placed_template(pc)
        or any(
            getattr(o, "disable_structure_placement_collision", True)
            for o in [G.get_game_mode(world), G.get_game_state(world)]
        )
    ):
        raise RuntimeError("需要默认碰撞，单机，已释放模板的世界")
    lookup = {
        x.get_name(): x
        for x in G.get_all_actors_of_class(world, U.PrimalStructure)
        if not isinstance(x, T)
    }
    actors = []
    saved = {}
    errors = []
    for stage, part, goals in zip(
        scene["stages"], job["parts"], job["targets"], strict=True
    ):
        target = dict(zip(part["ids"], goals, strict=True))
        for i, name, *_ in stage["comparison"]["pairs"]:
            a = lookup.pop(name)
            # The stock fallback may make the actual actor class differ from the input tier.
            expected = target[i]
            pos = [
                expected["loc"][k] + v
                for k, v in zip("xyz", stage["origin"], strict=True)
            ]
            if (
                path(a.get_class()) != expected["structure"]
                or a.targeting_team != pawn.targeting_team
                or math.dist(a.get_actor_location().to_tuple(), pos) > 0.1
            ):
                raise ValueError(f"原件、坐标或归属不符 #{i}")
            v = skintrace(a)
            actors.append(dict(id=i, **v))
            q = T.get_interim_template_entry_data(a)
            e = dict(
                actor=path(a),
                s=path(q.skin) or "None",
                mod=int(q.skin_id),
                family=int(q.skin_variant),
                params=list(q.skin_data.string_params),
                floats=list(q.skin_data.float_params),
                extra=[str(n) for n in q.skin_data.name_params],
                objects=[path(x) for x in q.skin_data.object_params],
                colors=list(q.colors),
                variant=str(q.variant),
                misc=str(q.misc_entry_data),
                flip=bool(q.is_flipped),
            )
            e["same"] = (
                all(
                    e[k] == v[h]
                    for k, h in zip(
                        [
                            "s",
                            "mod",
                            "family",
                            "params",
                            "floats",
                            "extra",
                            "objects",
                            "variant",
                        ],
                        [
                            "skin",
                            "mod",
                            "cosmetic",
                            "strings",
                            "floats",
                            "extras",
                            "objects",
                            "kind",
                        ],
                        strict=True,
                    )
                )
                and (e["colors"] or [0] * 6) == (v["colors"] or [0] * 6)
                and e["flip"] == bool(a.is_flipped)
            )
            if not e["same"]:
                errors.append(i)
            saved[str(i)] = e
    if lookup or len(saved) != scene["total"] or len(actors) != len(saved):
        raise RuntimeError("取样中丢失或重复了构件")
    result = dict(rechecked=len(actors), same=len(actors) - len(errors))
    for name in ["snapshot-native.json", "readback-native.json"]:
        if (folder / name).exists():
            raise FileExistsError(folder / name)
    store(folder / "snapshot-native.json", sorted(actors, key=lambda x: x["id"]))
    store(folder / "readback-native.json", dict(**result, items=saved))
    return dict(result, errors=errors[:6])
