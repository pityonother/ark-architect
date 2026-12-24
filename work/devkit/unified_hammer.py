"""One-series probe. Exec after verdict.py, scene.py and finish_sequence.py in owned PIE.

launch_unified(ops, new_folder, model_or_path, offset=(0, 0), quick=True)
starts the asynchronous stock hammer. Poll scene.json. Use a new folder and a
different XY offset for a repeat in this same standalone TestMapArea. No skin
is installed by this script and no placed actor or entitlement is edited.
"""

import uuid


_HISTORY = "ark_architect_unified_world_58"


def _appearance(row):
    return (row["skin"], row["skinId"], row["skinVariant"], row["skinData"])


def _model(source):
    if isinstance(source, dict):
        m = source
    else:
        src = Path(source).resolve(strict=True)
        if src.suffix.lower() == ".template":
            data = T.load_template(str(src))
            if not data or data.invalid_structure_count or data.invalid_skin_count:
                raise ValueError("原生文件缺失建筑或皮肤类，不使用降级副本")
            m = json.loads(T.export_template_to_string(data))
        elif src.suffix.lower() == ".json":
            m = json.loads(src.read_text("utf-8-sig"))
        else:
            raise ValueError("需要原生 JSON 或 .template")
    rows = m["entries"]
    if m["dataVersion"] != 1 or not 1 <= len(rows) <= 2000:
        raise ValueError("单锤仅支持版本 1 和 1 至 2,000 件")
    skins = {_appearance(r)[:3] for r in rows if r["skin"] != "None"}
    if len(skins) != 1:
        raise ValueError("本实验必须有且只有一个非空的皮肤类与系列组合")
    for row in rows:
        if not row["structure"].startswith("/Game/") or not row["structure"].endswith(
            "_C"
        ):
            raise ValueError("实测仅允许原版底层建筑")
        if not all(math.isfinite(v) for v in xyz(row) + rpy(row)):
            raise ValueError("坐标或角度无效")
        if row["skin"] == "None" and (
            row["skinId"] or row["skinVariant"] or any(row["skinData"].values())
        ):
            raise ValueError("无皮肤对照件不能携带隐藏的变体参数")
    json.dumps(m, allow_nan=False)
    return m


def _saved_order(want, got):
    """Align by geometry alone. The native save chooses its own origin and yaw."""
    if not want or len(want) != len(got):
        raise ValueError("回存件数不符")
    if sorted(r["structure"] for r in want) != sorted(r["structure"] for r in got):
        raise ValueError("回存建筑类不符")

    def center(rows):
        return [sum(r["loc"][k] for r in rows) / len(rows) for k in "xyz"]

    x0, y0, z0 = center(want)
    x1, y1, z1 = center(got)
    grid = collections.defaultdict(list)
    for j, row in enumerate(got):
        grid[row["structure"], *(round(v) for v in xyz(row))].append(j)
    counts = collections.Counter(r["structure"] for r in want)
    upright = [r for r in want if abs(math.cos(math.radians(rpy(r)[1]))) > 0.01]
    if not upright:
        raise ValueError("回存缺少朝向可判定的构件")
    anchor = min(upright, key=lambda r: counts[r["structure"]])
    angles = {
        rpy(r)[2] - rpy(anchor)[2] for r in got if r["structure"] == anchor["structure"]
    }
    solutions = {}
    for angle in angles:
        s, c = math.sin(math.radians(angle)), math.cos(math.radians(angle))
        matches, used = [], set()
        for r in want:
            x, y, z = xyz(r)
            pos = (
                x1 + c * (x - x0) - s * (y - y0),
                y1 + s * (x - x0) + c * (y - y0),
                z1 + z - z0,
            )
            roll, pitch, yaw = rpy(r)

            def keys(v):
                return {round(v - 0.11), round(v + 0.11)}

            candidates = [
                j
                for a in keys(pos[0])
                for b in keys(pos[1])
                for d in keys(pos[2])
                for j in grid.get((r["structure"], a, b, d), ())
                if math.dist(xyz(got[j]), pos) <= 0.1
                and rotation_error((roll, pitch, yaw + angle), rpy(got[j])) <= 0.1
            ]
            if len(candidates) != 1 or candidates[0] in used:
                break
            matches.append(candidates[0])
            used.add(candidates[0])
        if len(matches) == len(want):
            solutions[tuple(matches)] = angle
    if len(solutions) != 1:
        raise ValueError("不能按坐标和朝向唯一对应回存文件")
    return next(iter(solutions.items()))


def _actor_signature(a):
    return a.get_name(), int(a.structure_id), float(a.original_creation_time)


def _interim_appearance(actor):
    q = T.get_interim_template_entry_data(actor)
    return (
        path(q.skin) or "None",
        int(q.skin_id),
        int(q.skin_variant),
        dict(
            stringParams=list(q.skin_data.string_params),
            floatParams=list(q.skin_data.float_params),
            objectParams=[path(v) for v in q.skin_data.object_params],
            nameParams=[str(v) for v in q.skin_data.name_params],
        ),
    )


def _materials(actor):
    hits = []
    for comp in actor.get_components_by_class(U.StaticMeshComponent):
        if not comp.static_mesh or not comp.is_visible() or comp.hidden_in_game:
            continue
        for slot, mat in enumerate(comp.get_materials()):
            row = dict(mesh=path(comp.static_mesh), slot=slot, material=path(mat))
            if isinstance(mat, U.MaterialInstanceDynamic):
                try:
                    row["parent"] = path(mat.get_editor_property("parent"))
                except Exception as exc:
                    row["parentUnavailable"] = str(exc)[:120]
            hits.append(row)
    return hits


def _save_native(folder, tool):
    """Use SaveInterimTemplate, never compress the input as a 'readback'."""
    project = Path(
        U.Paths.convert_relative_path_to_full(U.Paths.project_dir())
    ).resolve()
    saved = Path(
        U.Paths.convert_relative_path_to_full(U.Paths.project_saved_dir())
    ).resolve()
    target = saved / "StructureTemplates"
    if (
        project.name != "ShooterGame"
        or not (project / "ShooterGame.uproject").is_file()
        or saved != project / "Saved"
        or target.resolve() != target
        or not target.is_dir()
    ):
        raise ValueError("只允许向当前编辑器项目的 Saved/StructureTemplates 临时写入")
    stamp = "AA_U_" + uuid.uuid4().hex[:18]
    src, dst = target / (stamp + ".template"), folder / "native-return.template"
    if any(target.glob(stamp + "*")) or dst.exists():
        raise FileExistsError("回存目标已存在")
    if not tool.save_interim_template(
        stamp, "ARK Architect", "Unified skin TestMapArea"
    ):
        raise RuntimeError("原版 SaveInterimTemplate 未成功")
    if not src.is_file() or src.resolve() != src:
        raise ValueError("原生保存路径与预期不一致")
    reread = T.load_template(str(src))
    if not reread:
        raise ValueError("原生文件读回失败")
    raw = json.loads(T.export_template_to_string(reread))
    if raw["name"] != stamp or raw["creator"] != "ARK Architect":
        raise ValueError("原生文件身份不符")
    content = src.read_bytes()
    with dst.open("xb") as out:
        out.write(content)
    if not content or dst.read_bytes() != content or src.read_bytes() != content:
        raise IOError("原生回存复制验证失败")
    src.unlink()  # Only our own named, reloaded, byte-identical temporary copy.
    write(folder, "native-return.json", raw)
    return raw


class UnifiedTrial(FinishSequence):
    def __init__(self, ops, folder, offset, native_save):
        self.offset = offset
        self.native_save = native_save
        self.prior = getattr(builtins, _HISTORY, {})
        self.initializing = True
        super().__init__(ops, folder, False)
        self.initializing = False
        if T.has_placed_template(self.pc):
            raise RuntimeError("测试世界中已有尚未完工的模板")
        if self.prior and offset in self.prior["offsets"]:
            raise ValueError("重跑需使用另一处空地")
        self.payload.update(
            offset=offset, previousCount=len(self.prior.get("built", ()))
        )

    def structures(self):
        live = super().structures()
        if self.initializing:
            if not live:
                self.prior = {}
            elif {_actor_signature(a) for a in live} != self.prior.get("built"):
                raise RuntimeError("该世界中存在其他构件，不复用现场")
        old = self.prior.get("built", ())
        return [a for a in live if _actor_signature(a) not in old]

    def tools(self):
        live = super().tools()
        if not self.prior:
            return live
        existing = self.prior["interim"]
        live = [t for t in live if not (path(t) in existing and t.is_interim_template)]
        if self.initializing:
            cursor = T.get_placing_template(self.pc)
            live = [
                t
                for t in live
                if not (
                    t == cursor
                    and t.is_preview_structure
                    and not t.is_auto_building
                    and not t.is_auto_skinning
                    and not t.placement_requested
                )
            ]
        return live

    def give(self, cls, n):
        # Test.setup calls use() once. Reusing the active item must not unequip it.
        if self.prior and cls == item_class(U.load_class(None, TOOL)):
            held = T.get_placing_template(self.pc)
            if held and held.is_preview_structure:

                class AlreadyHeld:
                    def use(inner):
                        if T.get_placing_template(
                            self.pc
                        ) != held or T.has_placed_template(self.pc):
                            raise RuntimeError("模板锤已切换")

                return AlreadyHeld()
        return super().give(cls, n)

    def position_player(self):
        if self.record["invalidSkins"]:
            raise RuntimeError("DevKit 未能解析输入皮肤，保留导入记录")
        self.record["lateralTrial"] = 0
        dx, dy = self.offset
        self.pawn.set_actor_location(U.Vector(38050 + dx, 28200 + dy, 118), False, True)
        self.pc.set_control_rotation(U.Rotator(0, -4.5, 0))

    def trigger(self):
        p = self.preview
        if p.wc_get_property_value("CurBuildMode") != 4 or p.setting_build_type not in (
            0,
            1,
            2,
        ):
            raise RuntimeError("模板锤未进入建造模式")
        for _ in range((2 - p.setting_build_type) % 3):
            p.call_method("HandleLeftKeyHold", args=())
        if p.setting_build_type != 2:
            raise RuntimeError("未能切到只使用指定材料")
        if not p.setting_auto_build_use_paint:
            p.call_method("HandleRightKeyPress", args=())
        super().trigger()

    def choose(self):
        screen = self.window("Skin")
        if (
            screen
            and "menu" not in self.record
            and screen.wc_get_property_value("HasLoadedSkins")
        ):
            prop = screen.wc_get_property_value
            entries = prop("AllSkinsBox")
            names = []
            for i in range(entries.get_children_count()):
                entry = entries.get_child_at(i)
                if "SkinHeader" not in entry.get_class().get_name():
                    names.append(str(entry.wc_get_property_value("SkinName")))
            self.record["menu"] = dict(
                hasTemplate=bool(prop("HasTemplateSkins")),
                unowned=bool(prop("TemplateHasUnownedSkins")),
                names=names,
            )
        super().choose()

    def photograph(self):
        # Observe before creating the interim selection. Its blue selection
        # overlay prevents checking the actual material in a screenshot.
        if not hasattr(self, "view_time"):
            origin = U.Vector(*self.record["origin"])
            eye, aim = (
                ((-1680, 35, 430), (325, 150, 354))
                if self.photo == "wide"
                else ((-1060, -655, 395), (345, 0, 338))
            )
            camera = self.ops.spawn(
                self.world, "/Script/Engine.CameraActor", origin + U.Vector(*eye)
            )
            if not camera or camera.get_world() != self.world:
                raise RuntimeError("无法创建测试相机")
            camera.set_actor_rotation(
                U.MathLibrary.find_look_at_rotation(
                    origin + U.Vector(*eye), origin + U.Vector(*aim)
                ),
                True,
            )
            lens = camera.get_component_by_class(U.CameraComponent)
            lens.set_field_of_view(67 if self.photo == "wide" else 60)
            lens.set_editor_property("constrain_aspect_ratio", False)
            self.pc.set_view_target_with_blend(camera, 0)
            self.view_time = time.monotonic()
            self.snapped = False
            self.step = self.advance
            return False
        elapsed = time.monotonic() - self.view_time
        if elapsed >= 3.5 and not self.snapped:
            self.snapped = True
            U.SystemLibrary.execute_console_command(
                self.world,
                'Shot Filename="' + (self.folder / "front.png").as_posix() + '"',
                self.pc,
            )
            return False
        return elapsed >= 5.5 and (any(self.folder.glob("front*.png")) or elapsed >= 12)

    def advance(self):
        self.restore_timing()
        if self.photo and not self.photograph():
            return
        actors = {a.get_name(): a for a in self.structures()}
        found = {i: actors[name] for i, name, *_ in self.record["comparison"]["pairs"]}
        if (
            len(found) != self.expected
            or len(actors) != self.expected
            or any(
                a.targeting_team != self.pawn.targeting_team for a in actors.values()
            )
        ):
            raise RuntimeError("完工后的建筑归属或数量不符")
        details = []
        for i, goal in enumerate(self.rows):
            actor = found[i]
            live = self.actor_record(actor, True)
            actual = (
                live["skin"],
                live["cosmeticId"],
                live["cosmeticVariant"],
                dict(
                    stringParams=live["skinStrings"],
                    floatParams=live["skinFloats"],
                    nameParams=live["skinNames"],
                    objectParams=live["skinObjects"],
                ),
            )
            interim = _interim_appearance(actor)
            details.append(
                dict(
                    id=i,
                    actor=live,
                    materials=_materials(actor),
                    wanted=_appearance(goal),
                    measured=actual,
                    interim=interim,
                    match=actual == _appearance(goal),
                    stable=interim == actual,
                )
            )
        write(self.folder, "appearances.json", details)
        result = self.payload["unified"] = dict(
            count=len(details),
            skinMatches=sum(r["match"] for r in details),
            interimMatches=sum(r["stable"] for r in details),
            mismatches=[r["id"] for r in details if not r["match"]],
            missingVisible=[
                r["id"] for r in details if not r["actor"]["visibleMeshes"]
            ],
            returnMatches=None,
        )
        history = dict(
            built={_actor_signature(a) for a in Test.structures(self)},
            offsets=set(self.prior.get("offsets", ())) | {self.offset},
            interim=set(self.prior.get("interim", ())),
        )
        setattr(builtins, _HISTORY, history)
        if self.native_save:
            anchor = next(
                (
                    i
                    for i, goal in enumerate(self.rows)
                    if "Floor_" in goal["structure"]
                ),
                0,
            )
            tool = T.static_create_interim_template(
                U.load_class(None, TOOL), found[anchor], False, True
            )
            if (
                not tool
                or not self.ops.is_valid(tool)
                or not tool.is_interim_template
                or tool.get_world() != self.world
                or path(tool.get_class()) != TOOL
            ):
                raise RuntimeError("原版锤未能从已建建筑创建临时模板")
            history["interim"].add(path(tool))
            omitted = [
                i for i, a in found.items() if not tool.interim_template_contains(a)
            ]
            result.update(autoOmitted=omitted, anchor=anchor)
            for i in omitted:
                if not tool.interim_template_contains(found[i]):
                    tool.add_to_interim_template(found[i], True, False)
            if len(tool.interim_template_data.entries) != self.expected or not all(
                tool.interim_template_contains(a) for a in found.values()
            ):
                raise RuntimeError("回存选择集缺少构件或包含其他组建筑")
            saved = _save_native(self.folder, tool)["entries"]
            order, yaw = _saved_order(self.rows, saved)
            result.update(
                returnOrder=order,
                returnYaw=yaw,
                returnMatches=sum(
                    _appearance(saved[j]) == d["wanted"] for d, j in zip(details, order)
                ),
                returnStable=sum(
                    _appearance(saved[j]) == d["measured"]
                    for d, j in zip(details, order)
                ),
            )
        result["parametersVerified"] = all(
            result[k] == self.expected
            for k in ("skinMatches", "interimMatches", "returnMatches", "returnStable")
        )
        super().advance()


def launch_unified(
    ops, folder, model_or_path, offset=(0, 0), quick=True, native_save=True, photo=None
):
    if hasattr(builtins, MARKER) or hasattr(
        builtins, "ark_architect_appearance_trial_58"
    ):
        raise RuntimeError("已有测试正在运行")
    if len(offset) != 2 or any(not math.isfinite(x) for x in offset):
        raise ValueError("需要平面偏移量，单位厘米")
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    if any(folder.iterdir()):
        raise FileExistsError("请使用新的空输出目录")
    model = _model(model_or_path)
    ids = list(range(len(model["entries"])))
    job = dict(
        id=folder.name,
        labSpeed="quick" if quick else "stock",
        parts=[dict(template=model, ids=ids)],
        ledge=False,
        snapTest=False,
    )
    write(folder, "job.json", job)
    trial = UnifiedTrial(ops, folder, tuple(offset), native_save)
    trial.photo = photo
    trial.handle = U.register_slate_post_tick_callback(trial.tick)
    setattr(builtins, MARKER, trial)
    return dict(
        pid=os.getpid(), world=path(trial.world), folder=str(folder), count=len(ids)
    )
