"""Read-only observations around normal out-of-material stops in TestMapArea.

Evaluated after verdict, scene, rose_sequence and finish_sequence by the
independent PIE driver. Restrict the trial to one known 12-foundation control.
Nothing here registers an item, creates a skin selection or changes a variant.
"""

CONTROL_SIGNATURE = 'e8b5cf2c04071ca977cd54fb85054bceefc9592d9fa30b2ece70fbeae8593673'


class PauseTrial(FinishSequence):
    def position_player(self):
        self.method, = self.req['how']
        self.apply_while_building = self.method == 'build'
        self.record['method'] = self.method
        self.floor, = self.cart
        if self.cart[self.floor] != 12 or self.quantity(self.floor) != 0:
            raise ValueError('需要空背包和 12 件同种材料')
        self.instalments = [5, 5, 2] if self.req['interrupt'] else [12]
        self.cart[self.floor] = self.instalments[0]
        self.wave = 0
        self.log = []
        self.active = None
        Test.position_player(self)

    def sample(self, event):
        t = self.tool
        if not self.ops.is_valid(t):
            raise RuntimeError('本次对照的原模板已被释放')
        ref = path(t)
        if self.active and ref != self.active:
            raise RuntimeError('间隔期间切换了模板')
        self.active = ref
        raw = json.loads(T.export_template_to_string(t.template_data))
        progress = [int(i) for i in t.built_indices]
        actors = [dict(name=a.get_name(), skin=path(a.structure_skin_class),
                       strings=list(a.skin_persistent_data.string_params)) for a in self.structures()]
        snap = dict(at=round(time.monotonic()-self.start, 3), event=event, ref=ref,
                    preview=path(self.preview), auto=bool(self.preview.is_auto_building),
                    skin=bool(self.preview.setting_auto_build_apply_variant),
                    paint=bool(self.preview.setting_auto_build_use_paint),
                    enabled=bool(self.preview.setting_auto_build_all),
                    built=progress, available=self.quantity(self.floor),
                    rows=[dict(idx=i, ref=self.mapping[i], cls=e['skin'], family=e['skinVariant'],
                               strings=e['skinData']['stringParams']) for i, e in enumerate(raw['entries'])],
                    actors=actors)
        self.log.append(snap)
        write(self.folder, 'stops.json', self.log)

    def trigger(self):
        if self.preview.is_auto_building or not self.preview.setting_auto_build_use_paint:
            raise ValueError('试验启动状态不符')
        self.record.setdefault('uploadFlags', dict(auto=True, paint=True, skin=self.apply_while_building))
        self.sample('start' if not self.wave else 'resume')
        Test.trigger(self)

    def note(self):
        if self.ops.is_valid(self.tool) and len(self.tool.built_indices) != self.last_count:
            self.sample('batch')
        return Test.note(self)

    def retry(self):
        if not self.note():
            return
        if self.preview.is_auto_building or self.tool.is_auto_building:
            return self.proceed(self.observe, .2)
        if (self.wave+1 >= len(self.instalments)
                or self.last_count != sum(self.instalments[:self.wave+1]) or self.quantity(self.floor)):
            raise ValueError('提前停止的原因与预设备料不一致')
        self.sample('stop')
        self.wave += 1
        qty = self.instalments[self.wave]
        if not self.give(self.floor, qty) or self.quantity(self.floor) != qty:
            raise ValueError('不能正常补料')
        self.record['materials'][self.floor.get_name()].setdefault('restocked', []).append(qty)
        self.proceed(self.trigger, 1.1)

    def inspect(self):
        self.record['instalments'] = self.instalments
        if self.method == 'build':
            return Test.inspect(self)
        return super().inspect()

    def next_stage(self):
        if self.method == 'build':
            return Test.next_stage(self)
        return super().next_stage()

    def advance(self):
        write(self.folder, 'final-01.json', self.built_actors())
        super().advance()


def begin(ops, folder, diagnostic=False):
    if diagnostic or hasattr(builtins, MARKER):
        raise RuntimeError('仅在独立空白的 DevKit 单机世界跑对照')
    trial = PauseTrial(ops, folder, False)
    job = trial.req
    if (job.get('snapTest') or job.get('ledge') or signature(job['parts']) != CONTROL_SIGNATURE
            or job['how'] not in (['menu'], ['build']) or type(job.get('interrupt')) is not bool):
        raise ValueError('这组测试只接受原始 12 件对照')
    trial.handle = U.register_slate_post_tick_callback(trial.tick)
    setattr(builtins, MARKER, trial)
    return dict(pid=os.getpid(), world=path(trial.world), count=len(trial.plans))
