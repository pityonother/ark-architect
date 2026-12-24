"""An isolated *post-build* study using the visible skin wheel in UE 5.8 PIE.

Evaluate after cosmetic_trial.py in an owned standalone TestMapArea. Never applied
as a fallback during a hammer run. Does not issue server calls, write structure
properties, alter mod ownership, or automate a retail client. A saved template
cannot replay this code. The native and later snapshots always remain separate.
"""
from collections import deque
import builtins
import re
import time
import traceback


WHEEL_KEY = 'ark_architect_visible_wheel_58'


def menu_choice(pc, actor, category, index, caption):
    pc.set_multi_use_wheel_category(category, None, actor)
    entries = [m for m in actor.get_multi_use_entries(pc)
               if m.wheel_category == category and m.use_index == index
               and not m.disable_use and not m.hide_from_ui and m.client_side_only
               and str(m.use_string).startswith(caption)]
    if len(entries) != 1:
        raise ValueError(f'皮肤轮盘缺少唯一可用选项 {index}')
    return entries[0]


def current(actor):
    state = actor.skin_persistent_data
    values = list(state.string_params)
    if (state.float_params or state.name_params or state.object_params
            or values and (len(values) != 1 or not re.fullmatch(r'VRT\^[0-9]+', values[0]))):
        raise ValueError('轮盘包含未识别的状态')
    return int(values[0].partition('^')[2]) if values else 0


def next_variant(ref, i, goal):
    """Return False for a completed target. Never roll over or retry a missed response."""
    actor, entry = ref.pairs[i]
    if (not ref.ops.is_valid(actor) or actor.get_world() != ref.w
            or actor.targeting_team != ref.pawn.targeting_team
            or not actor.allow_structure_access(ref.pc)
            or not actor.has_applied_custom_cosmetic()
            or not actor.structure_skin_class
            or actor.structure_skin_class.get_path_name() != entry['skin']
            or entry['skinId'] != 1375642
            or actor.my_custom_cosmetic_structure_skin_id != entry['skinId']
            or actor.my_custom_cosmetic_structure_skin_variant_id != entry['skinVariant']):
        raise ValueError(f'皮肤类别或游戏允许的访问条件不符 #{i}')
    if not 1 <= goal <= 80 or entry['skinData']['stringParams'] != [f'VRT^{goal}']:
        raise ValueError('目标变体与模板不符')
    value = current(actor)
    if value == goal:
        return False
    if value > goal:
        raise ValueError('轮盘超出目标，已停止')
    try:
        menu_choice(ref.pc, actor, 0, 7400, '[Skin Settings]')
        option = menu_choice(ref.pc, actor, 7400, 10000, 'Variant: ')
        actor.client_multi_use(ref.pc, option.use_index)
        observed = current(actor)
        if observed != value + 1:
            raise ValueError(f'轮盘没有按预期前进 #{i} / {value} → {observed}')
        return True
    finally:
        ref.pc.set_multi_use_wheel_category(0, None, actor)


class WheelStudy:
    def __init__(self, ref, label='wheel', ids=None, rate=1):
        ref.guard()
        if (hasattr(builtins, WHEEL_KEY) or hasattr(builtins, MARKER)
                or hasattr(builtins, 'ark_architect_hammer_58')
                or not (ref.folder/'snapshot-native.json').is_file()
                or not re.fullmatch(r'wheel[-a-z0-9]*', label)
                or not ref.scene['engine'].startswith('5.8.')
                or ids is not None and (not ids or not set(ids).issubset(ref.pairs))):
            raise ValueError('需要本次独立场景的原生快照和空闲的 5.8 试验环境')
        self.folder = ref.folder
        self.log = self.folder/(label+'-progress.json')
        self.out = self.folder/(label+'-steps.json')
        if (self.log.exists() or self.out.exists() or (self.folder/f'snapshot-{label}.json').exists()):
            raise FileExistsError(label)
        self.start = time.monotonic()
        self.report = []
        # Keep the observed 0.25 s visual and 0.33 s persistence intervals
        # separate from Slate tick frequency. Do not alter either game timer.
        self.after = self.after_world = 0
        self.ref = ref
        self.label = label
        self.todo = deque()
        self.count = self.correct = self.expect = 0
        self.last = -3
        original = {a['id']: a for a in read(self.folder/'snapshot-native.json')}
        if original.keys() != ref.pairs.keys():
            raise ValueError('原始实体与世界不同')
        for i, (actor, e) in sorted(ref.pairs.items()):
            if actor.get_name() != original[i]['name']:
                raise ValueError('实体发生变化')
            if e['skin'] == 'None' or ids is not None and i not in ids:
                continue
            actual = list(actor.skin_persistent_data.string_params)
            want = e['skinData']['stringParams']
            if actual == want:
                self.correct += 1
                continue
            if not (len(want) == 1 and re.fullmatch(r'VRT\^[1-9][0-9]?', want[0])):
                raise ValueError('不支持其他皮肤状态')
            initial = current(actor)
            goal = int(want[0].split('^')[1])
            if not initial < goal <= 80:
                raise ValueError('轮盘需要回绕，已停止')
            self.todo.append((i, goal, initial))
            self.expect += goal-initial
        self.total = len(self.todo)
        self.late = None
        self.setup_clock()
        self.status('running')
        self.handle = U.register_slate_post_tick_callback(self.tick)
        setattr(builtins, WHEEL_KEY, self)
        try:
            self.set_rate(rate)
        except Exception:
            self.finish('error', '无法切换独立场景的测试速度')
            raise

    def setup_clock(self):
        self.ref.guard()
        self.clock_initial = U.GameplayStatics.get_global_time_dilation(self.ref.w)
        if abs(self.clock_initial-1) > .0001:
            raise ValueError('仅在时间倍率为 1 的独立测试场景中开始')
        self.rate, self.rates = 1, []

    def set_rate(self, rate):
        """Change PIE playback only. Do not shorten the required game-time interval."""
        self.ref.guard()
        if type(rate) is not int or rate not in (1, 2, 4, 6, 8):
            raise ValueError('不支持的试验速度')
        if rate != self.rate:
            U.GameplayStatics.set_global_time_dilation(self.ref.w, float(rate))
            self.rate = rate
        self.rates.append(dict(step=self.count, at=round(time.monotonic()-self.start, 3),
                               rate=self.rate, world=U.GameplayStatics.get_time_seconds(self.ref.w)))

    def status(self, state, msg=None):
        self.last = time.monotonic()
        self.progress = dict(state=state, initial=self.correct, total=self.total, done=len(self.report),
                             steps=self.count, expectedSteps=self.expect, elapsed=round(self.last-self.start, 2),
                             reason=msg, nextId=self.todo[0][0] if self.todo else None,
                             clock=self.rates, restored=getattr(self, 'restored', None))
        store(self.log, self.progress)

    def finish(self, state, msg=None):
        U.unregister_slate_post_tick_callback(self.handle)
        if getattr(builtins, WHEEL_KEY, None) is self:
            delattr(builtins, WHEEL_KEY)
        self.restored = False
        if self.ref.ops.is_valid(self.ref.w) and self.ref.ed.get_game_world() == self.ref.w:
            if self.rate != 1:
                U.GameplayStatics.set_global_time_dilation(self.ref.w, self.clock_initial)
            self.restored = abs(U.GameplayStatics.get_global_time_dilation(self.ref.w)-self.clock_initial) < .0001
        if state == 'done' and not self.restored:
            state, msg = 'error', '无法确认原场景恢复正常倍率'
        store(self.out, self.report)
        self.status(state, msg)

    def tick(self, dt):
        try:
            self.ref.guard()
            if (self.folder/'cancel').is_file():
                return self.finish('cancelled')
            now = time.monotonic()
            if self.late:
                if now-self.late > 3:
                    if self.expect != self.count or self.total != len(self.report):
                        raise ValueError('轮盘步数和实际操作不同')
                    self.ref.snapshot(self.label)
                    self.finish('done')
                return
            if now-self.last >= 3:
                self.status('running')
            if not self.todo:
                self.late = now
                return
            world_now = U.GameplayStatics.get_time_seconds(self.ref.w)
            if now < self.after or world_now < self.after_world:
                return
            i, goal, initial = self.todo[0]
            if next_variant(self.ref, i, goal):
                self.count += 1
                # Both native waits use UWorld::TimeSeconds. Keep the extra
                # wall-clock wait only for the unaccelerated reference.
                self.after = time.monotonic() + (.40 if self.rate == 1 else 0.)
                self.after_world = U.GameplayStatics.get_time_seconds(self.ref.w) + .40
            else:
                actor = self.ref.pairs[i][0]
                self.report.append([i, initial, goal, actor.get_name()])
                self.todo.popleft()
        except Exception:
            self.finish('error', traceback.format_exc()[-1050:])
