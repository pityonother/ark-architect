"""Exercise the ordinary Complete / Apply Skins / Template Skins buttons.

Evaluated by the 5.8 worker after verdict.py, scene.py and rose_sequence.py
inside a private, local TestMapArea. There is no per-actor fallback here.
"""


class FinishSequence(Test):
    apply_while_building = False

    def position_player(self):
        title, anchor, delta, pose = steps_for(self.req)[self.stage]
        if self.plan['ids'][0] != anchor:
            raise ValueError('本段的首件不符')
        self.payload['roseSequence'] = True
        self.payload['roseCompact'] = bool(self.req.get('roseCompact'))
        self.record['plannedDelta'] = delta
        self.record['anchor'] = anchor
        if pose is None:
            return super().position_player()
        # Placement must agree with the first confirmed origin plus the saved
        # delta. Never accumulate translations from one placed stage to another.
        base = self.completed[0]['origin']
        self.origin = tuple(a+b for a, b in zip(base, delta))
        x, y, z, pitch, yaw = pose
        self.record['lateralTrial'] = 52
        self.pawn.set_actor_location(U.Vector(base[0]+x, base[1]+y, z), False, True)
        self.pc.set_control_rotation(U.Rotator(0, pitch, yaw))

    def place(self):
        if self.stage and self.preview.are_assets_loaded and not T.has_placed_template(self.pc):
            p = self.preview
            if (not p.placement_requested and p.wc_get_property_value('CurBuildMode') == 3
                    and any(abs(d) > .01 for d in p.get_actor_rotation().to_tuple())):
                raise RuntimeError('吸附方向与原稿不符，本段未落锤')
        super().place()

    def trigger(self):
        if not self.preview.setting_auto_build_use_paint or self.diagnostic:
            raise RuntimeError('分系列试验需保留染色和游戏原生自动建造')
        self.record['flags'] = dict(build=bool(self.preview.setting_auto_build_all),
                                    apply=bool(self.preview.setting_auto_build_apply_variant),
                                    paint=bool(self.preview.setting_auto_build_use_paint),
                                    resolve=bool(getattr(self.preview,'should_resolve_skins',False)))
        super().trigger()

    def window(self, suffix):
        name = 'TemplateTool_' + suffix
        obj = U.load_class(None, '/Game/PrimalEarth/Structures/Templates/UI/'+name+'.'+name+'_C')
        shown = [s for s in U.WidgetLibrary.get_all_widgets_of_class(self.world, obj, True)
                 if self.ops.is_valid(s) and s.is_visible() and s.is_in_viewport() and s.get_is_enabled()]
        if len(shown) > 1:
            raise RuntimeError('检测到多个模板锤窗口，未操作')
        return next(iter(shown), None)

    @staticmethod
    def click(ui, key):
        b = ui.wc_get_property_value(key)
        if not b or not b.is_visible() or not b.get_is_this_and_parents_enabled():
            raise RuntimeError('游戏未启用按钮 '+key)
        b.mimick_clicked(False)

    def choose(self):
        row = self.record
        if row.get('accepted'):
            return
        if not row.get('skinPicker'):
            screen = self.window('Complete')
            if not screen:
                return
            self.click(screen, 'SkinsButton')
            row['skinPicker'] = True
            return self.proceed(self.next_stage, .9)
        screen = self.window('Skin')
        if not screen:
            return
        prop = screen.wc_get_property_value
        if not prop('HasLoadedSkins'):
            return
        if not prop('HasTemplateSkins') or prop('TemplateHasUnownedSkins'):
            raise RuntimeError('游戏未允许应用整组模板皮肤，已停止')
        selected = prop('SelectedSkinsBox')
        if not row.get('selected'):
            entries = prop('AllSkinsBox')
            if selected.get_children_count() or not entries.get_children_count():
                raise RuntimeError('皮肤选项初始状态不符')
            option = entries.get_child_at(0)
            if (str(option.wc_get_property_value('SkinName')) != 'Template Skins'
                    or option.wc_get_property_value('IsSelected') or not option.is_visible()):
                raise RuntimeError('找不到 Template Skins 选项，未操作其他外观')
            self.click(option, 'TheButton')
            row['selected'] = True
            return self.proceed(self.next_stage, 1.2)
        if (selected.get_children_count() != 1
                or str(selected.get_child_at(0).wc_get_property_value('SkinName')) != 'Template Skins'):
            raise RuntimeError('未能核实只选中模板自身的皮肤')
        self.click(screen, 'AcceptButton')
        row['accepted'] = True
        self.status('applying', '已选择模板皮肤，等待游戏分批应用变体')

    def inspect(self):
        super().inspect()
        if not self.progress['done'] and self.step == self.next_stage:
            self.deadline = time.monotonic()+max(240, .75*self.expected)
            self.settled = None
            self.record['beforeComparison'] = self.record['comparison']

    def sample_menu(self, live_tools):
        # SkinnedIndices records *visits*, not successes. Keep an independent
        # prefix for checking that a placeholder persists across multiple ticks.
        if not self.record.get('accepted') or time.monotonic() < getattr(self, 'peek_at', 0):
            return
        self.peek_at = time.monotonic() + (.015 if self.pace == 'quick' else .24)
        # A completed tool can be GC'd between callbacks. Even IsValid() can
        # fail during Python-to-UObject conversion on a collected wrapper.
        tool = next((t for t in live_tools if path(t)==self.record.get('placedTemplate')), None)
        if tool is None or not tool.is_auto_skinning:
            return
        snapshots = self.record.setdefault('skinChecks', [])
        n = len(tool.skinned_indices)
        if snapshots and n == snapshots[-1]['visited']:
            return
        after = snapshots[-1]['visited'] if snapshots else 0
        visits = [self.plan['ids'][self.mapping[k]] for k in list(tool.skinned_indices)[after:]]
        snapshots.append(dict(visited=n, ids=visits, at=round(time.time()-self.record['started'], 4),
                              series=[s.custom_variant_id for s in tool.skins_to_apply]))

    def next_stage(self):
        if time.monotonic() > self.deadline:
            raise TimeoutError('等待游戏完成外观超时，已保留本段的记录')
        # Some builds release the placed-template reference as soon as the
        # skin pass starts. Consult live tools, never a stale UObject wrapper.
        tools = [t for t in self.tools() if self.ops.is_valid(t)]
        self.sample_menu(tools)
        if any(t.is_auto_building or t.is_auto_skinning for t in tools):
            self.settled = None
            if self.record.get('accepted') and time.monotonic() >= getattr(self,'next_count',0):
                self.next_count = time.monotonic() + 2
                count = sum(bool(a.skin_persistent_data.string_params)
                            for a in self.structures() if a.get_name() not in self.before)
                total = sum(e['skin'] != 'None' for e in self.rows)
                self.progress.update(applied=count, requested=total)
                self.status('applying','游戏正在应用本段皮肤，已读到 %d / %d 件变体' % (count,total))
            return
        if T.has_placed_template(self.pc):
            if 'openedAutomatically' in self.record:
                return self.choose()
            placed = next((t for t in tools if path(t)==self.record.get('placedTemplate')), None)
            if (placed is None or len(placed.built_indices) != self.expected
                    or self.preview.setting_auto_build_apply_variant):
                raise RuntimeError('自动建造未完成或选择了建造时应用外观')
            opened = bool(self.window('Complete'))
            self.record['openedAutomatically'] = opened
            if not opened:
                self.preview.call_method('HandleClicked_-_Complete', args=())
            self.status('choice', '正在核对完工菜单和模板皮肤选项')
            return self.proceed(self.next_stage, 1.)
        if not self.record.get('accepted'):
            raise RuntimeError('未确认应用模板皮肤，未开始下一段')
        if self.settled is None:
            self.settled = time.monotonic()
        if time.monotonic()-self.settled < 4:
            return
        actors = self.built_actors()
        q = compare(self.rows, self.base, actors, self.plan['ids'])
        self.record['comparison'] = q
        write(self.folder, 'actors-%02d-after.json' % (self.stage+1), actors)
        if q['missing'] or q['unexpected'] or len(actors) != self.expected:
            write(self.folder, 'check-%02d.json' % (self.stage+1), self.record)
            return self.finish('partial', '应用外观后构件数量或姿态出现变化')
        self.progress.pop('applied',None)
        self.progress.pop('requested',None)
        self.advance()


def launch_sequence(ops, folder):
    if hasattr(builtins, MARKER):
        raise RuntimeError('已有实测正在进行')
    source = json.loads((folder/'source-job.json').read_text('utf-8-sig'))
    trial = FinishSequence(ops, folder, False)
    if trial.req != prepare(source):
        raise ValueError('待验证分段与保存的原稿不同')
    trial.handle = U.register_slate_post_tick_callback(trial.tick)
    setattr(builtins, MARKER, trial)
    return {'pid': os.getpid(), 'world': path(trial.world), 'stageCount': len(trial.plans)}
