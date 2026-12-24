"""Opt-in tests only, evaluated after scene.py and finish_sequence.py in owned PIE.

The only inputs are fixed, host-validated stock plans. Inventory is supplied to
the lab pawn just like the main worker. The hammer does all placement. Skin
selection always uses the inherited game UI confirmation, never actor writes.
"""


class RoseTrial(FinishSequence):
    def position_player(self):
        self.method = self.req['how'][self.stage]
        anchors = self.req.get('anchors', (0, 8))
        _, anchor, delta, pose = STEPS[anchors[self.stage]]
        if self.req.get('design')=='caps-to-uprights-v1' and anchor==366:
            # The walkway is present from stage one on this route. At the
            # old camera position the window snapped one floor too far out.
            pose = (5020, -248, 118, -4.5, 180)
        if self.plan['ids'][0] != anchor or self.method not in ('build', 'menu'):
            raise ValueError('分段对位点或建造方式不符')
        self.record.update(plannedDelta=delta, anchor=anchor, method=self.method)
        self.apply_while_building = self.method == 'build'
        self.deferred = {}
        self.full_cart = self.cart.copy()
        if self.req.get('supplies'):
            self.prepare_stock()
        if pose is None:
            return Test.position_player(self)
        base = self.completed[0]['origin']
        self.origin = tuple(a+b for a, b in zip(base, delta))
        x, y, z, pitch, yaw = pose
        self.record['lateralTrial'] = 52
        self.pawn.set_actor_location(U.Vector(base[0]+x, base[1]+y, z), False, True)
        self.pc.set_control_rotation(U.Rotator(0, pitch, yaw))

    def prepare_stock(self):
        batches = self.req['supplies'][self.stage]
        if batches == [[False, 'all']]:
            return
        if (self.stage != 0 or len(batches) != 2 or batches[1] != [False, 'all']
                or batches[0][0] is not True or self.method != 'menu'):
            raise ValueError('不支持的分批备料')
        names = {'PrimalItemStructure_' + k + '_C': n for k, n in batches[0][1].items()}
        first = collections.Counter({c: n for c, n in self.cart.items() if c.get_name() in names})
        if {c.get_name(): n for c, n in first.items()} != names:
            raise ValueError('实际物品类型与试验备料表不同')
        self.deferred = self.full_cart - first
        if not self.deferred:
            raise ValueError('第二批物品为空')
        self.apply_while_building = True
        self.cart = first
        self.record['stock'] = [dict(at=0, skin=True, supplies=names)]

    def trigger(self):
        p = self.preview
        if self.diagnostic or not p.setting_auto_build_use_paint:
            raise RuntimeError('试验只支持原生自动建造并保留染色')
        if self.req.get('useExactItem'):
            if p.wc_get_property_value('CurBuildMode') != 4 or p.setting_build_type not in (0, 1, 2):
                raise RuntimeError('当前锤不在可切换材料的施工模式')
            for _ in range((2 - p.setting_build_type) % 3):
                p.call_method('HandleLeftKeyHold', args=())
            if p.setting_build_type != 2:
                raise RuntimeError('无法从原版锤切到只使用指定材料')
        flags = dict(auto=bool(p.setting_auto_build_all), paint=bool(p.setting_auto_build_use_paint),
                     skin=bool(p.setting_auto_build_apply_variant), materialMode=int(p.setting_build_type))
        self.record.setdefault('uploadFlags', flags)
        self.record.setdefault('pressesAt', []).append(dict(at=self.last_count, **flags))
        return Test.trigger(self)

    def retry(self):
        if not self.deferred:
            return Test.retry(self)
        if not self.note():
            return
        if self.tool.is_auto_building or self.preview.is_auto_building:
            self.proceed(self.observe, .2)
            return
        if self.last_count < sum(self.cart.values()):
            # The pawn can be in the way of #1732. Use the standard re-position
            # test. Do not change skin settings or give furniture prematurely.
            return Test.retry(self)
        if self.last_count != sum(self.cart.values()) or not self.preview.setting_auto_build_apply_variant:
            raise ValueError('第一批未按计划完成')
        built = [self.plan['ids'][self.mapping[j]] for j in self.tool.built_indices]
        later = {i for i, e in zip(self.plan['ids'], self.rows) if e['skinVariant'] == 48121}
        if set(self.plan['ids']) - set(built) != later:
            raise ValueError('余下的构件混入其他系列，未补料')
        self.record['stock'][0]['builtIds'] = built
        self.preview.call_method('HandleRightKeyHold', args=())
        self.apply_while_building = False
        for cls, count in self.deferred.items():
            if self.quantity(cls) or not self.give(cls, count) or self.quantity(cls) != count:
                raise RuntimeError('第二批物品数与计划不同')
            self.record['materials'][cls.get_name()] = dict(required=count, before=count)
        supplies = {c.get_name(): n for c, n in self.deferred.items()}
        self.record['stock'].append(dict(at=self.last_count, skin=False, supplies=supplies))
        self.deferred.clear()
        self.cart = self.full_cart
        self.status('restock', '家具与灯具备料完成，继续同一锤的施工')
        self.proceed(self.trigger, .8)

    def inspect(self):
        if self.deferred:
            raise RuntimeError('第一批尚有阻碍，保留记录并停止补料')
        if self.method == 'build':
            return Test.inspect(self)
        return super().inspect()

    def next_stage(self):
        if self.method == 'build':
            return Test.next_stage(self)
        return super().next_stage()

    def advance(self):
        write(self.folder, 'final-%02d.json' % (self.stage+1), self.built_actors())
        write(self.folder, 'check-%02d.json' % (self.stage+1), self.record)
        return super().advance()


class SupplyTrial(RoseTrial):
    """Only resupply when ordinary auto-build has stopped. No placement overrides."""

    def position_player(self):
        super().position_player()
        if self.method != 'menu' or self.deferred or self.req.get('supplies'):
            raise ValueError('多批试验不接受其他施工方式')
        items = {c.get_name(): c for c in self.cart}
        self.batches = []
        total = collections.Counter()
        for skin, batch in self.req['waves'][self.stage]:
            quantities = collections.Counter({items['PrimalItemStructure_'+k+'_C']: n for k, n in batch.items()})
            if type(skin) is not bool or not quantities or any(
                    type(n) is not int or n < 1 for n in quantities.values()):
                raise ValueError('建筑备料数量异常')
            total.update(quantities)
            self.batches.append((skin, quantities))
        if total != self.full_cart or self.batches[-1][0] or any(self.quantity(c) for c in total):
            raise ValueError('每一批备料必须与本次实物清单完全一致且完工前已关闭施工套皮肤')
        self.index = 0
        self.completed_ids = set()
        self.apply_while_building, self.cart = self.batches[0]
        self.record['stock'] = [self.batch_record(0)]

    def batch_record(self, built):
        skin, items = self.batches[self.index]
        return dict(at=built, skin=skin, supplies={c.get_name(): n for c, n in items.items()})

    def received(self):
        return sum(sum(batch.values()) for _, batch in self.batches[:self.index+1])

    def batch_end(self):
        ids = [self.plan['ids'][self.mapping[i]] for i in self.tool.built_indices]
        batch = self.record['stock'][-1]
        if not self.completed_ids.issubset(ids) or len(set(ids)) != len(ids):
            raise ValueError('已建构件发生变化')
        batch.update(builtIds=[i for i in ids if i not in self.completed_ids],
                     left={c.get_name(): q for c in self.full_cart if (q := self.quantity(c))})
        self.completed_ids.update(ids)
        write(self.folder, 'stock-%02d.json' % (self.stage+1), self.record['stock'])

    def retry(self):
        if self.index+1 == len(self.batches):
            return Test.retry(self)
        if not self.note():
            return
        if self.tool.is_auto_building or self.preview.is_auto_building:
            return self.proceed(self.observe, .2)
        if self.last_count < self.received():
            # If the pawn is in the way, let the parent's eligible batch
            # checks find a playable position. Do not give downstream stock.
            self.batch_end()
            self.completed_ids.difference_update(self.record['stock'][-1]['builtIds'])
            return Test.retry(self)
        if self.last_count != self.received() or any(self.quantity(c) for c in self.full_cart):
            raise ValueError('使用的材料与当前批次不符')
        self.batch_end()
        self.index += 1
        skin, stock = self.batches[self.index]
        for cls, qty in stock.items():
            for count in range(qty, 0, -100):
                if not self.give(cls, min(100, count)):
                    raise RuntimeError('补料失败')
            if self.quantity(cls) != qty:
                raise RuntimeError('补充材料数量不符')
            rec = self.record['materials'].setdefault(cls.get_name(), dict(required=0, before=0))
            rec['required'] += qty
            rec['before'] += qty
        self.cart = self.full_cart
        if bool(self.preview.setting_auto_build_apply_variant) != skin:
            self.preview.call_method('HandleRightKeyHold', args=())
        self.apply_while_building = skin
        self.record['stock'].append(self.batch_record(self.last_count))
        self.status('restock', '同一锤第 %d 次备料，继续原生自动建造' % (self.index+1))
        self.proceed(self.trigger, .85)

    def inspect(self):
        if self.ops.is_valid(self.tool):
            self.batch_end()
        if self.index+1 < len(self.batches):
            self.cart = collections.Counter({c: n for c, n in self.cart.items()
                                             if c.get_name() in self.record['materials']})
        return super().inspect()


def launch_study(ops, folder, digest):
    if hasattr(builtins, MARKER):
        raise RuntimeError('已有实测正在进行')
    trial_type = SupplyTrial if 'waves' in json.loads((folder/'job.json').read_text('utf-8-sig')) else RoseTrial
    trial = trial_type(ops, folder, False)
    if (trial.req.get('ledge') or not trial.req.get('dreamhouse') or not trial.req.get('snapTest')
            or trial.req.get('fingerprint') != STOCK or signature(trial.req) != digest):
        raise ValueError('试验与主机验证过的原稿不符')
    trial.handle = U.register_slate_post_tick_callback(trial.tick)
    setattr(builtins, MARKER, trial)
    return dict(pid=os.getpid(), world=path(trial.world), count=len(trial.plans))
