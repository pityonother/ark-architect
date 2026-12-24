"""UE 5.8 PIE template-hammer test. Run by the dedicated worker in its own TestMapArea."""
import builtins
import collections
import json
import math
import os
from pathlib import Path
import time
import traceback

import unreal as U

G = U.GameplayStatics
T = U.PrimalStructureTemplate
TOOL = '/Game/PrimalEarth/Structures/Templates/StructureBP_TemplateTool.StructureBP_TemplateTool_C'
MARKER = 'ark_architect_hammer_58'


def path(obj):
    return obj.get_path_name() if obj else None


def write(folder, name, data):
    dest = folder / name
    tmp = dest.with_suffix('.writing')
    tmp.write_text(json.dumps(data, ensure_ascii=False, default=str), encoding='utf-8')
    # On Windows a transient reader (indexer, antivirus or the results UI)
    # can deny FILE_SHARE_DELETE. A stale progress sample must not stop PIE.
    for delay in (0, .005, .012, .025, .05, .1):
        if delay:
            time.sleep(delay)
        try:
            tmp.replace(dest)
            return
        except PermissionError:
            if name=='progress.json' and not data.get('done') and delay>=.012:
                return
            if delay==.1:
                raise


def item_class(cls):
    return U.get_default_object(cls).get_editor_property('ConsumesPrimalItem')


class Test:
    def __init__(self, ops, folder, diagnostic):
        self.ops, self.folder, self.diagnostic = ops, Path(folder), diagnostic
        self.req = json.loads((self.folder / 'job.json').read_text('utf-8-sig'))
        self.pace = self.req.get('labSpeed', 'stock')
        if self.pace not in ('stock', 'quick') or (diagnostic and self.pace != 'stock'):
            raise ValueError('速度设置仅支持单机原版建造对照')
        self.timing = None
        self.ed = U.get_editor_subsystem(U.UnrealEditorSubsystem)
        self.world = self.ed.get_game_world()
        self.pc = G.get_player_controller(self.world, 0)
        self.pawn = G.get_player_pawn(self.world, 0)
        self.check_world()
        if self.structures() or self.tools():
            raise RuntimeError('只在空白的验证世界启动。请重新打开独立验证场景。')
        self.start = self.last = time.monotonic()
        self.next = self.start
        self.stage = -1
        self.origin = None
        self.pad = None
        self.tool = self.preview = None
        self.last_count = self.confirmations = self.presses = 0
        self.plans = self.req['parts']
        self.completed = []
        self.payload = dict(start=time.time(), world=path(self.world), engine=U.SystemLibrary.get_engine_version(),
                            diagnostic=diagnostic, defaultCollision=True, stages=self.completed,
                            total=sum(len(s['ids']) for s in self.plans), stageCount=len(self.plans),
                            job=self.req.get('id',''), fingerprint=self.req.get('fingerprint',''))
        self.progress = dict(phase='starting', stage=0, built=0, total=self.payload['total'],
                             stageCount=len(self.plans), steps=0, relocations=0, done=False)
        self.step = self.setup
        self.press_down = False
        self.player_moves = []
        self.status('preparing', '正在准备本地测试角色和模板锤')

    def check_world(self):
        if (self.ops.STATE.get('pie', {}).get('mode') != 'standalone' or not self.world
                or not self.ops.is_valid(self.world) or self.ed.get_game_world() != self.world
                or '/UEDPIE_0_TestMapArea.' not in path(self.world) or not self.pc
                or not self.ops.is_valid(self.pc) or not self.pc.has_authority()
                or not self.pawn or not self.ops.is_valid(self.pawn)):
            raise RuntimeError('验证需要独立的 TestMapArea 单机 PIE 和本地玩家')
        if any(o.disable_structure_placement_collision for o in
               [G.get_game_mode(self.world), G.get_game_state(self.world)]):
            raise RuntimeError('当前世界未启用默认的建筑放置碰撞，实测已停止')

    def tools(self):
        return list(G.get_all_actors_of_class(self.world, T))

    def configure_timing(self, tool):
        """Play the owned TestMapArea faster. Both hammer delays are edit-defaults-only."""
        if self.timing is not None:
            self.restore_timing()
        self.check_world()
        if (tool != self.tool or tool == self.preview or tool.get_world() != self.world
                or tool not in self.tools() or tool.is_auto_building or tool.is_auto_skinning):
            raise RuntimeError('找不到本次独立世界的空闲模板锤')
        def settings():
            return dict(build=tool.auto_build_batch_delay, skins=tool.auto_skin_batch_delay,
                        buildSize=tool.auto_build_batch_size, skinSize=tool.auto_skin_batch_size)
        before = settings()
        clock = G.get_global_time_dilation(self.world)
        t = self.record['timing'] = dict(preset=self.pace, original=before, priorClock=clock)
        if self.pace == 'quick':
            if abs(clock - 1.) > .0001:
                raise RuntimeError('加速需要原始时间倍率为 1 的独立场景')
            self.timing = clock
            G.set_global_time_dilation(self.world, 8.)
        t.update(observed=settings(), rate=G.get_global_time_dilation(self.world))
        if t['observed'] != before or self.pace == 'quick' and abs(t['rate']-8.) > .0001:
            raise RuntimeError('单机试验倍率或内置间隔读回异常')

    def restore_timing(self):
        if self.timing is None:
            return
        prior = self.timing
        if self.ops.is_valid(self.world) and self.ed.get_game_world() == self.world:
            G.set_global_time_dilation(self.world, prior)
            current = G.get_global_time_dilation(self.world)
            self.record['timing']['restoredClock'] = current
            if abs(current - prior) > .0001:
                raise RuntimeError('独立场景时间倍率还原失败')
        self.timing = None

    def structures(self):
        return [s for s in G.get_all_actors_of_class(self.world, U.PrimalStructure)
                if not isinstance(s, T)]

    def status(self, phase, message):
        self.progress.update(phase=phase, message=message, seconds=round(time.monotonic()-self.start, 1))
        write(self.folder, 'progress.json', self.progress)

    def proceed(self, fn, after=.1):
        self.step, self.next = fn, time.monotonic() + after

    def press(self):
        if self.press_down:
            raise RuntimeError('上一条模板锤操作尚未结束')
        self.pc.on_start_fire()
        self.press_down = True

    def finish(self, state, message):
        try:
            self.restore_timing()
        except Exception as err:
            state, message = 'error', message + '。倍率还原异常 ' + str(err)[:150]
        if hasattr(builtins, MARKER):
            U.unregister_slate_post_tick_callback(self.handle)
            delattr(builtins, MARKER)
        if self.press_down and self.ops.is_valid(self.pc):
            self.pc.on_stop_fire()
            self.press_down = False
        self.payload.update(state=state, detail=message, stop=time.time(), moves=self.player_moves)
        self.progress['done'] = True
        write(self.folder, 'scene.json', self.payload)
        self.status(state, message)

    def tick(self, delta):
        try:
            if self.press_down:
                if self.ops.is_valid(self.pc):
                    self.pc.on_stop_fire()
                self.press_down = False
            if time.monotonic() < self.next:
                return
            self.check_world()
            if (self.folder / 'cancel').exists():
                return self.finish('cancelled', '已按要求停止本次验证')
            if time.monotonic()-self.start > max(300, 120*len(self.plans) + self.payload['total']*2.8):
                raise TimeoutError('本次验证耗时超过限制，进度已保留')
            self.next = time.monotonic()+(.031 if self.timing is not None else .09)
            self.step()
        except Exception as exc:
            self.payload['exception'] = traceback.format_exc()
            self.finish('error', str(exc)[:320] or type(exc).__name__)

    def quantity(self, cls):
        return sum(i.wc_get_property_value('ItemQuantity') for i in self.pawn.my_inventory_component.inventory_items
                   if i and i.get_class()==cls)

    def give(self, cls, n):
        return self.ops.give_item(self.pawn, path(cls), n, self.world)

    def setup(self):
        self.stage += 1
        self.progress.pop('lastPlaced',None)
        self.plan = self.plans[self.stage]
        self.before = {a.get_name() for a in self.structures()}
        self.progress.update(stage=self.stage+1, stageBuilt=0, stageTotal=len(self.plan['ids']))
        self.status('loading', '正在读取模板、核对建筑类和准备材料')
        self.rows = self.plan['template']['entries']
        data = T.import_template_from_string(json.dumps(self.plan['template'], ensure_ascii=False))
        if not data or data.invalid_structure_count or len(data.entries) != len(self.rows):
            raise RuntimeError('DevKit 无法读取全部建筑类，未启动施工')
        self.expected = len(data.entries)
        self.record = dict(name=self.plan['template']['name'], count=self.expected, ids=self.plan['ids'],
                           invalidSkins=data.invalid_skin_count, steps=[], moves=[], materials={})
        self.completed.append(self.record)
        self.serial = T.compress_template(data)
        if not self.serial:
            raise RuntimeError('DevKit 未能生成原生模板')
        file = self.folder / ('%02d.template' % (self.stage + 1))
        file.write_bytes(bytes(self.serial))
        check = T.load_template(str(file))
        self.record['nativeCount'] = len(check.entries) if check else 0
        if not check or check.invalid_structure_count or len(check.entries)!=self.expected:
            raise RuntimeError('原生模板仅读回 %d / %d 件。请检查建筑类及相对原点的范围（横向各 ±4500、高度 ±6000 厘米）' %
                               (self.record['nativeCount'],self.expected))
        self.data = check
        fresh = json.loads(T.export_template_to_string(check))
        self.record['nativeRoundtrip'] = fresh == self.plan['template']
        if not self.record['nativeRoundtrip']:
            write(self.folder, 'roundtrip-%02d.json' % (self.stage+1), fresh)
        self.cart = collections.Counter(item_class(e.structure) for e in self.data.entries)
        if None in self.cart:
            raise RuntimeError('存在无法取得放置物品的建筑')
        self.pc.set_view_target_with_blend(self.pawn, 0.)
        self.position_player()
        for cls, n in self.cart.items():
            before = self.quantity(cls)
            for count in range(n-before, 0, -100):
                if not self.give(cls, min(100,count)):
                    raise RuntimeError('备料失败 · '+cls.get_name())
            have = self.quantity(cls)
            self.record['materials'][cls.get_name()] = dict(required=n, before=have)
            if have < n:
                raise RuntimeError('物品数量不足 · '+cls.get_name())
        if self.stage==0:
            h = self.give(item_class(U.load_class(None, TOOL)), 1)
            if not h:
                raise RuntimeError('无法取得模板锤')
            h.use()
        self.deadline = time.monotonic()+60
        self.confirmations = self.last_count = self.presses = 0
        self.preview = self.tool = None
        self.seen_stands = set()
        self.proceed(self.equip, .7)

    def position_player(self):
        lateral = 52 if self.stage and self.req.get('snapTest') else 0
        self.record['lateralTrial'] = lateral
        self.pawn.set_actor_location(U.Vector(38050,28200+lateral,118), False, True)
        self.pc.set_control_rotation(U.Rotator(0,-4.5,0))

    def equip(self):
        p = T.get_placing_template(self.pc)
        if not p or not self.pawn.current_weapon or 'ClipboardAndHammer' not in path(self.pawn.current_weapon):
            if time.monotonic()>self.deadline:
                raise TimeoutError('角色未能装备模板锤')
            return
        if T.has_placed_template(self.pc) or not p.is_preview_structure:
            raise RuntimeError('独立测试世界中出现了另一份未完成的模板')
        self.preview = p
        p.call_method('ChangeBuildMode', args=(3,))
        p.template_data = self.data
        p.template_binary_data = self.serial
        p.start_creating_preview()
        p.prepare_template_preview_snaps()
        self.record['weapon'] = self.pawn.current_weapon.get_class().get_name()
        self.deadline = time.monotonic()+100
        self.status('preview', '游戏正在加载预览、吸附点和皮肤')
        self.proceed(self.place,1.6)

    def place(self):
        p = self.preview
        if time.monotonic()>self.deadline:
            raise TimeoutError('游戏未能加载预览或确认落点')
        if not p.are_assets_loaded:
            return
        if T.has_placed_template(self.pc):
            return self.proceed(self.placed)
        mode = p.wc_get_property_value('CurBuildMode')
        # The initial player-ready event can cancel an unconfirmed preview
        # during cold mesh compilation. Never replay an actual placement.
        if (mode==0 and not self.confirmations and not p.placement_requested
                and not len(p.template_data.entries) and self.record.get('reopens',0)<2):
            self.record['reopens']=self.record.get('reopens',0)+1
            self.status('preview','首次加载已完成，正在重新打开尚未放置的预览')
            self.deadline=time.monotonic()+45
            return self.proceed(self.equip, 1.2)
        if mode!=3 or p.placement_requested:
            return
        if self.confirmations>=2:
            raise RuntimeError('模板锤两次均未请求放置，未创建建筑')
        r, data = p.is_allowed_to_build(self.pc, p.get_actor_location(), p.get_actor_rotation(),
                                       U.PlacementData(), False, self.pc.get_control_rotation(), False, False, None)
        pt = p.get_actor_location().to_tuple()
        self.record.update(preview=list(pt), previewCode=r, snapped=bool(data.snapped),
                           snapParent=path(data.parent_structure), dlc=list(p.template_has_unowned_dlc_entries(self.pc)))
        if data.snapped and data.parent_structure:
            self.record['parentLocation'] = data.parent_structure.get_actor_location().to_tuple()
        if self.record['lateralTrial'] and not data.snapped:
            raise RuntimeError('偏移站位后没有取得游戏原生吸附，已停止本段施工')
        if r != 1:
            raise RuntimeError('游戏拒绝模板整体落点，返回值 '+str(r))
        if self.origin and math.dist(pt,self.origin)>.08:
            raise RuntimeError('第 %d 段预览原点偏差 %.2f 厘米，已停止施工以免错位。' %
                               (self.stage+1, math.dist(pt,self.origin)))
        self.confirmations += 1
        self.press()
        self.proceed(self.placed, 1.0)

    def placed(self):
        p = self.preview
        if time.monotonic()>self.deadline:
            raise TimeoutError('模板锤没有返回已放置的模板')
        if not T.has_placed_template(self.pc):
            if not p.placement_requested and p.wc_get_property_value('CurBuildMode')==3:
                self.proceed(self.place,1.1)
            return
        active = [t for t in self.tools() if t!=p]
        if len(active)!=1 or p.wc_get_property_value('CurBuildMode')!=4:
            return
        self.tool = t = active[0]
        self.record['placedTemplate'] = path(t)
        if not t.can_start_auto_building(self.pc):
            return
        self.base = t.get_actor_location().to_tuple()
        rot = t.get_actor_rotation().to_tuple()
        self.origin = self.origin or self.base
        self.configure_timing(t)
        self.record.update(origin=self.base, rotation=rot, displacement=math.dist(self.base,self.origin),
                           interval=t.auto_build_batch_delay, batchSize=t.auto_build_batch_size,
                           maxDistance=t.max_auto_build_distance)
        if self.record['displacement'] > .08 or any(abs(a)>.01 for a in rot):
            raise RuntimeError('游戏确认后的原点或角度不同，已停止分段验证')
        ordered = json.loads(T.export_template_to_string(t.template_data))
        self.mapping, changes = match_upload(self.rows, ordered['entries'])
        self.record.update(order=self.mapping, changedOnUpload=changes)
        write(self.folder,'ordered-%02d.json'%(self.stage+1),ordered)
        if not p.setting_auto_build_all:
            p.call_method('HandleLeftKeyPress', args=())
        if bool(p.setting_auto_build_apply_variant) != self.apply_while_building:
            p.call_method('HandleRightKeyHold', args=())
        self.record['started'] = time.time()
        self.record['firstStand'] = self.pawn.get_actor_location().to_tuple()
        self.record['paintEnabled'] = bool(p.setting_auto_build_use_paint)
        self.proceed(self.trigger, .5)

    apply_while_building = True

    def trigger(self):
        if (not self.preview.setting_auto_build_all or
                bool(self.preview.setting_auto_build_apply_variant) != self.apply_while_building):
            raise RuntimeError('游戏自动建造或应用外观的选项不符')
        self.last = time.monotonic()
        if not self.diagnostic:
            if not self.preview.is_auto_building:
                self.record.setdefault('pressTimeline', []).append(dict(
                    at=self.last_count, time=round(time.time()-self.record['started'], 4),
                    auto=bool(self.preview.setting_auto_build_all),
                    skin=bool(self.preview.setting_auto_build_apply_variant),
                    paint=bool(self.preview.setting_auto_build_use_paint),
                    materialMode=int(self.preview.setting_build_type)))
                self.press()
                self.presses += 1
            self.proceed(self.observe, .25)
        else:
            self.proceed(self.scan, .09)
        self.status('building','正在分批诊断' if self.diagnostic else '游戏模板锤正在自动建造')

    def note(self):
        t = self.tool
        if not self.ops.is_valid(t):
            return self.proceed(self.inspect, 1.0)
        n = len(t.built_indices)
        if n != self.last_count:
            self.record_order()
            self.last = time.monotonic()
            delta = n-self.last_count
            self.last_count = n
            self.record['steps'].append([round(time.time()-self.record['started'],2), n, delta])
            self.progress.update(built=len(self.before)+n,stageBuilt=n,steps=self.progress['steps']+1)
            self.status('building','正在分批诊断' if self.diagnostic else '游戏模板锤正在自动建造')
        if n>=self.expected:
            self.proceed(self.inspect, 1.25)
            return False
        return True

    def record_order(self):
        """BuiltIndices is insertion order. A sorted set is only useful for finding missing entries."""
        if not self.ops.is_valid(self.tool):
            return
        uploaded = list(self.tool.built_indices)
        order = [self.plan['ids'][self.mapping[k]] for k in uploaded]
        previous = self.record.get('builtOrder', [])
        if len(set(order)) != len(order) or order[:len(previous)] != previous:
            raise ValueError('实测建造顺序前缀发生变化，不用排序结果替代')
        if len(order) > len(previous):
            first = len(previous)
            event = dict(at=round(time.time()-self.record['started'], 4), count=len(order),
                         ids=order[first:])
            self.record.setdefault('orderEvents', []).append(event)
            # BuiltStructures is the hammer's map from upload index to actor.
            # Read while the template is still alive. Do not infer identity from
            # actor suffixes, proximity, material, or the requested VRT.
            actors = self.tool.built_structures
            points = []
            for seq in range(first, len(order)):
                key = uploaded[seq]
                s = actors[key] if key in actors else None
                sample = self.actor_record(s) if s and self.ops.is_valid(s) else None
                points.append(dict(id=order[seq], built=seq, upload=key, file=self.mapping[key],
                                   actor=sample))
            history = self.record.get('pressTimeline', [])
            line = dict(stage=self.stage+1, observed=event['at'], count=event['count'],
                        press=self.presses, settings=history[-1] if history else None,
                        origin=self.base, entries=points)
            with (self.folder/'placement-events.jsonl').open('a', encoding='utf8') as log:
                log.write(json.dumps(line, ensure_ascii=False, default=str) + '\n')
            # Bounded UI excerpt. The append-only log retains the entire batch.
            last = points[-1]
            spec = self.rows[last['file']]
            self.progress['lastPlaced'] = dict(**last, stage=self.stage+1, observed=event['at'],
                wanted=dict(cl=spec['structure'], skin=spec['skin'], family=spec['skinVariant'],
                            strings=(spec.get('skinData') or {}).get('stringParams', []),
                            params=spec.get('skinData') or {}))
        self.record['builtOrder'] = order

    def scan(self):
        # Developer diagnosis only. Never count this as the automatic gameplay test.
        if not self.note():
            return
        batch = self.tool.get_auto_build_batch(self.pc,True,True) or []
        if batch and self.tool.try_build_batch(self.pc,batch):
            return
        self.proceed(self.retry,.16)

    def observe(self):
        if not self.note():
            return
        if self.preview.is_auto_building:
            self.record['autoObserved'] = True
            if time.monotonic()-self.last > max(38, self.record['interval']*12):
                raise TimeoutError('游戏仍在自动施工状态，但长时间未增加构件')
        elif time.monotonic()-self.last > max(4.6, self.record['interval']*2.25):
            self.proceed(self.retry)

    def ledge(self):
        # Only for the stepped-footprint test. This is a PIE ground surface,
        # never a template component or a change to the persistent map.
        shape = next((s for s in G.get_all_actors_of_class(self.world,U.StaticMeshActor)
                      if s.get_name()=='SM_Template_Map_Floor_27'), None)
        if not shape:
            raise RuntimeError('无法找到测试关卡的地面模型')
        loc = U.Vector(*self.base)+U.Vector(-260,0,325)
        self.pad = self.ops.spawn(self.world,'/Script/Engine.StaticMeshActor',loc)
        self.pad.tags=['ArchitectTestLedge']
        c = self.pad.static_mesh_component
        c.set_mobility(U.ComponentMobility.MOVABLE)
        c.set_static_mesh(shape.static_mesh_component.static_mesh)
        self.pad.set_actor_scale3d(U.Vector(2.84,3.8,2.0))
        c.set_collision_profile_name(shape.static_mesh_component.get_collision_profile_name())
        c.set_mobility(U.ComponentMobility.STATIC)
        self.record['ledge'] = dict(at=self.last_count, height=325, position=loc.to_tuple(), profile=str(c.get_collision_profile_name()))

    def retry(self):
        if not self.note():
            return
        if self.req.get('ledge') and self.pad is None:
            self.ledge()
            self.status('reposition','已记录平面结果，接入 325 厘米测试高台')
            return self.proceed(self.trigger, .65)
        t = self.tool
        built = set(t.built_indices)
        pending = [i for i in range(self.expected) if i not in built]
        here, old_view = self.pawn.get_actor_location(), self.pc.get_control_rotation()
        center = U.Vector(*self.base)
        targets = [(2017,0,115),(-24,-1000,553),(0,2000,115),(0,-2000,115),(-2017,0,115)]
        seen = set()
        for i in pending:
            pos = self.rows[self.mapping[i]]['loc']
            tile = (round(pos['x']/1000),round(pos['y']/1000))
            if tile not in seen:
                seen.add(tile)
                x, y = tile
                targets.extend([(x*1000+dx, y*1000+dy,115)
                                for dx,dy in ((-1400,0),(1400,0),(0,1400),(0,-1400))])
                if len(seen)>=16:
                    break
        self.status('reposition','正在检查角色距离和剩余构件的放置条件')
        for offset in targets:
            key = (len(pending),offset)
            if key in self.seen_stands:
                continue
            self.seen_stands.add(key)
            pt = center+U.Vector(*offset)
            self.pawn.set_actor_location(pt,False,True)
            self.pc.set_control_rotation(U.MathLibrary.find_look_at_rotation(pt,center+U.Vector(0,0,650)))
            batch = t.get_auto_build_batch(self.pc,True,True) or []
            if batch:
                move = dict(built=self.last_count,offset=offset,eligible=[a.entry_index for a in batch])
                self.record['moves'].append(move)
                self.player_moves.append(move)
                self.progress['relocations'] = len(self.player_moves)
                return self.proceed(self.trigger,.24)
        self.pawn.set_actor_location(here,False,True)
        self.pc.set_control_rotation(old_view)
        self.proceed(self.inspect,.4)

    def explain(self, i):
        t = self.tool
        entry = t.template_data.entries[i]
        probe = U.PlacementData()
        pos = t.get_actor_location()+entry.loc
        probe.template_structure, probe.template_index = t, i
        probe.adjusted_location, probe.adjusted_rotation = pos, entry.rot
        code, hit = U.get_default_object(entry.structure).is_allowed_to_build(
            self.pc,pos,entry.rot,probe,False,U.Rotator(),True,True,None)
        reason = {-3:'未找到可用吸附点', -2:'放置区域受阻', 0:'放置条件未满足',
                  -8:'当前朝向或翻转未通过检查'}.get(code,'游戏放置检查未通过')
        if code>0:
            reason='有候选位置，检查物品、距离或前置件'
        # A single, reversible eligibility query on the idle test tool.
        # Never build a changed copy or save it as the source template.
        accepts = False
        if entry.is_flipped and not self.preview.is_auto_building:
            other = entry.copy()
            try:
                other.import_text('(bIsFlipped=False)')
                t.template_data.entries[i] = other
                accepts = bool(t.can_build_template_entry(self.pc,i,False,True,True,False))
            finally:
                t.template_data.entries[i] = entry
            if accepts:
                reason = '取消翻转后游戏允许放置'
        return dict(index=self.plan['ids'][self.mapping[i]], gameIndex=i, code=code,
                    reason=reason, snap=hit.snapped, parent=path(hit.parent_structure), acceptsUnflipped=accepts)

    @staticmethod
    def actor_record(s, components=False):
        data = s.skin_persistent_data
        meshes = [c for c in s.get_components_by_class(U.StaticMeshComponent)
                  if c.static_mesh and c.is_visible() and not c.hidden_in_game]
        row = dict(name=s.get_name(), cl=path(s.get_class()), structureId=int(s.structure_id),
                   created=float(s.original_creation_time), placedStamp=str(s.original_placed_time_stamp),
                   location=s.get_actor_location().to_tuple(), rotation=s.get_actor_rotation().to_tuple(),
                   flip=bool(s.is_flipped), skin=path(s.structure_skin_class) or 'None',
                   colors=list(s.structure_colors), variant=str(s.current_variant_tag),
                   skinStrings=list(data.string_params), skinFloats=list(data.float_params),
                   skinNames=[str(x) for x in data.name_params],
                   skinObjects=[path(x) for x in data.object_params],
                   visibleMeshes=[path(c.static_mesh) for c in meshes],
                   cosmeticId=int(s.my_custom_cosmetic_structure_skin_id),
                   cosmeticVariant=int(s.my_custom_cosmetic_structure_skin_variant_id))
        if components:
            row['visible'] = []
            for c in meshes:
                t = c.get_world_transform()
                local = t.make_relative(s.get_actor_transform())
                row['visible'].append(dict(asset=path(c.static_mesh), materials=[path(m) for m in c.get_materials()],
                                           world=[v.to_tuple() for v in t.to_tuple()],
                                           local=[v.to_tuple() for v in local.to_tuple()]))
        return row

    def built_actors(self):
        return [self.actor_record(s, True) for s in self.structures() if s.get_name() not in self.before]

    def inspect(self):
        self.record_order()
        actors = self.built_actors()
        findings = compare(self.rows,self.base,actors,self.plan['ids'])
        write(self.folder,'actors-%02d.json'%(self.stage+1),actors)
        self.record['elapsed'] = round(time.time()-self.record['started'],2)
        self.record['fireCount'] = self.presses
        self.record['comparison'] = findings
        self.record['issues'] = []
        for cls in self.cart:
            self.record['materials'][cls.get_name()]['after'] = self.quantity(cls)
        n = findings['matched']
        total = sum(r['comparison']['matched'] for r in self.completed)
        self.progress.update(built=total,stageBuilt=n)
        if self.ops.is_valid(self.tool):
            built = set(self.tool.built_indices)
            self.record['builtIndices'] = sorted(built)
            for i in range(self.expected):
                if i not in built:
                    self.record['issues'].append(self.explain(i))
        if findings['missing'] or findings['unexpected'] or len(actors)!=self.expected:
            return self.finish('partial','本段核对到 %d / %d 件，已记录未完成的构件' % (n,self.expected))
        if not self.diagnostic and not (self.record.get('autoObserved') or self.presses and n<=5):
            return self.finish('error','未观察到游戏进入自动建造状态')
        self.status('joining','本段已核对，正在使用模板锤的完成操作')
        self.deadline = time.monotonic()+45
        self.proceed(self.next_stage,.35)

    def next_stage(self):
        if time.monotonic()>self.deadline:
            raise TimeoutError('前一段模板未释放，下一段尚未开始')
        if self.preview.is_auto_building or self.preview.is_auto_skinning:
            return
        if T.has_placed_template(self.pc):
            if self.record.get('confirmed'):
                return
            if (not self.ops.is_valid(self.tool) or len(self.tool.built_indices)!=self.expected
                    or not self.preview.setting_auto_build_apply_variant):
                raise RuntimeError('游戏尚未确认施工完成，保留现场记录')
            # Same no-argument handler as StructureBP_TemplateTool's Complete
            # button. It releases the template via the owner buff, not a destroy.
            self.preview.call_method('HandleClicked_-_Complete',args=())
            self.record['confirmed'] = True
            self.proceed(self.next_stage,.9)
            return
        self.advance()

    def advance(self):
        self.restore_timing()
        final_path = 'final-%02d.json' % (self.stage+1)
        if not (self.folder/final_path).exists():
            write(self.folder, final_path, self.built_actors())
        self.record['remainingAfterComplete'] = len(self.structures())
        if self.payload.get('roseSequence'):
            write(self.folder, 'check-%02d.json' % (self.stage+1), self.record)
        total = sum(r['count'] for r in self.completed)
        if self.record['remainingAfterComplete'] != total:
            raise RuntimeError('点击完成后实体数量发生了变化，已停止衔接')
        if self.stage+1<len(self.plans):
            self.proceed(self.setup)
        else:
            self.finish('complete','已核对全部 %d 件实体建筑'%total)


def launch(ops, folder, diagnostic=False):
    if hasattr(builtins, MARKER):
        raise RuntimeError('当前编辑器已有一个验证任务')
    test = Test(ops, folder, diagnostic)
    test.handle = U.register_slate_post_tick_callback(test.tick)
    setattr(builtins, MARKER, test)
    return {'pid':os.getpid(), 'world':path(test.world), 'stageCount':len(test.plans)}
