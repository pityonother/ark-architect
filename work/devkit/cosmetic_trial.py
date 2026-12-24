"""Read the real PIE components after the native hammer run.

Use only with this worker-owned test world. The optional second pass exercises
the same two RPCs as StructureSkinBase.HandleVariantClientMultiuse on actors
that already have exactly the requested skin. It never installs a skin, changes
the template, writes an actor property or changes a game entitlement.
"""
from pathlib import Path
import builtins
import json
import math
import re
import time
import traceback

import unreal as U

G = U.GameplayStatics
T = U.PrimalStructureTemplate
MARKER = 'ark_architect_appearance_trial_58'


def path(obj):
    return obj.get_path_name() if obj else None


def read(file):
    return json.loads(file.read_text('utf-8-sig'))


def store(file, data):
    stage = file.with_suffix('.writing')
    stage.write_text(json.dumps(data, ensure_ascii=False), 'utf8')
    # A concurrent Windows progress read can briefly deny FILE_SHARE_DELETE.
    for delay in (0,.005,.012,.025,.05,.1):
        if delay:
            time.sleep(delay)
        try:
            stage.replace(file)
            return
        except PermissionError:
            if delay==.1:
                raise


def skintrace(s):
    visible = []
    for c in s.get_components_by_class(U.StaticMeshComponent):
        if not c.static_mesh or not c.is_visible() or c.hidden_in_game:
            continue
        transform = c.get_world_transform()
        local = transform.make_relative(s.get_actor_transform())
        visible.append(dict(asset=path(c.static_mesh), materials=[path(m) for m in c.get_materials()],
                            world=[v.to_tuple() for v in transform.to_tuple()],
                            local=[v.to_tuple() for v in local.to_tuple()]))
    return dict(name=s.get_name(), cl=path(s.get_class()), location=s.get_actor_location().to_tuple(),
                rotation=s.get_actor_rotation().to_tuple(), skin=path(s.structure_skin_class) or 'None',
                mod=int(s.my_custom_cosmetic_structure_skin_id),
                cosmetic=int(s.my_custom_cosmetic_structure_skin_variant_id),
                applied=bool(s.has_applied_custom_cosmetic()), owned=bool(s.is_custom_cosmetic_owned()),
                kind=str(s.current_variant_tag), strings=list(s.skin_persistent_data.string_params),
                floats=list(s.skin_persistent_data.float_params),
                extras=[str(n) for n in s.skin_persistent_data.name_params],
                objects=[path(n) for n in s.skin_persistent_data.object_params],
                colors=list(s.structure_colors), visible=visible)


def read_materials(pairs):
    """Read the visible material assignments after saving the actor snapshot.

    An actor dye byte does not describe a shader. Only inspect the color
    parameter for a single uniform mask. Never set a material or a parameter.
    """
    mask_index = {f'T_{color}_VT'.casefold(): i for i, color in
                  enumerate(('Red', 'Green', 'Blue', 'Cyan', 'Magenta', 'Yellow'))}
    values = []
    for i, (actor, row) in pairs.items():
        if row['skin'] == 'None':
            continue
        for c in actor.get_components_by_class(U.StaticMeshComponent):
            if not c.static_mesh or not c.is_visible() or c.hidden_in_game:
                continue
            mesh = path(c.static_mesh)
            for slot, material in enumerate(c.get_materials()):
                data = dict(id=i, mesh=mesh, slot=slot, material=path(material))
                values.append(data)
                if not isinstance(material, U.MaterialInstanceDynamic):
                    continue
                try:
                    data['parent'] = path(material.get_editor_property('parent'))
                    mask = material.get_texture_parameter_value('ColorizationMask')
                    data['mask'] = path(mask)
                    region = mask_index.get(mask.get_name().casefold()) if mask else None
                    if region is None:
                        continue
                    color = material.get_vector_parameter_value('Color' + str(region))
                    data.update(region=region, dye=int(actor.structure_colors[region]),
                                rgba=[color.r, color.g, color.b, color.a])
                except Exception as exc:
                    data['unavailable'] = type(exc).__name__
    return values


class Trial:
    def __init__(self, ops, folder):
        self.ops = ops
        self.folder = Path(folder)
        self.scene = read(self.folder/'scene.json')
        self.job = read(self.folder/'job.json')
        if (self.scene['state'] != 'complete' or self.scene['diagnostic'] or not self.scene['defaultCollision']
                or self.scene['job'] != self.job['id']):
            raise RuntimeError('需要当前任务的完整原版自动建造记录')
        self.ed = U.get_editor_subsystem(U.UnrealEditorSubsystem)
        self.w = self.ed.get_game_world()
        self.pc = G.get_player_controller(self.w, 0)
        self.pawn = G.get_player_pawn(self.w, 0)
        self.guard()
        actors = {a.get_name(): a for a in G.get_all_actors_of_class(self.w, U.PrimalStructure)
                  if not isinstance(a, T)}
        self.pairs = {}
        for stage, plan in zip(self.scene['stages'], self.job['parts']):
            rows = dict(zip(plan['ids'], plan['template']['entries']))
            for i, name, *_ in stage['comparison']['pairs']:
                row, actor = rows[i], actors.pop(name)
                loc = [row['loc'][k]+v for k,v in zip('xyz',stage['origin'])]
                if (i in self.pairs or path(actor.get_class()) != row['structure']
                        or math.dist(actor.get_actor_location().to_tuple(),loc) > .1
                        or actor.targeting_team != self.pawn.targeting_team):
                    raise RuntimeError('核对实体失败，已停止试验')
                self.pairs[i] = actor, row
        if actors or len(self.pairs)!=self.scene['total']:
            raise RuntimeError('场内构件与自动建造记录不一致')

    def guard(self):
        if (self.ops.STATE.get('pie',{}).get('mode')!='standalone' or not self.ops.is_valid(self.w)
                or self.ed.get_game_world()!=self.w or '/UEDPIE_0_TestMapArea.' not in path(self.w)
                or not self.ops.is_valid(self.pc) or not self.pc.has_authority()
                or not self.ops.is_valid(self.pawn) or T.has_placed_template(self.pc)):
            raise RuntimeError('外观复测仅限已结束自动施工的独立 TestMapArea')
        if any(o.disable_structure_placement_collision for o in
               [G.get_game_mode(self.w), G.get_game_state(self.w)]):
            raise RuntimeError('未使用默认碰撞')

    def snapshot(self, label):
        self.guard()
        if not re.fullmatch(r'[A-Za-z0-9_-]+', label):
            raise ValueError(label)
        file = self.folder/('snapshot-'+label+'.json')
        if file.exists():
            raise FileExistsError(file)
        rows = [dict(id=i, **skintrace(s)) for i,(s,_) in self.pairs.items()]
        store(file, rows)
        # A separate, optional observation. Never change a grade or a native
        # row based on material defaults. Only for the verified local design.
        if self.job.get('roseSequence') and label == 'native':
            try:
                result = read_materials(self.pairs)
                store(self.folder/'runtime-materials.json', dict(slots=result))
            except Exception:
                U.log_warning('Material readback unavailable: ' + traceback.format_exc()[-350:])
        return dict(label=label, count=len(rows), classes=sum(a['skin']!='None' for a in rows),
                    strings=sum(bool(a['strings']) for a in rows),
                    meshes=len({c['asset'] for a in rows for c in a['visible']}))

    @staticmethod
    def matches(s, e):
        return (e['skinId']==1375642 and e['skinVariant'] in (48115,48117,48119,48121)
                and e['skin'].startswith('/DollhouseDeluxe/Blueprints/')
                and path(s.structure_skin_class)==e['skin'] and s.has_applied_custom_cosmetic()
                and int(s.my_custom_cosmetic_structure_skin_id)==e['skinId']
                and int(s.my_custom_cosmetic_structure_skin_variant_id)==e['skinVariant'])

    def eligible(self, i):
        s,e = self.pairs[i]
        data = e['skinData']
        if (not self.matches(s,e) or any(data.get(k) for k in ('nameParams','floatParams','objectParams'))
                or len(data.get('stringParams',[]))!=1):
            return False
        if not isinstance(data['stringParams'][0],str):
            return False
        match = re.fullmatch(r'VRT\^([1-9][0-9]{0,3})', data['stringParams'][0])
        if not match:
            return False
        current = s.skin_persistent_data
        if current.float_params or current.name_params or current.object_params:
            return False
        if any(not re.fullmatch(r'VRT\^[0-9]+', str(q)) for q in current.string_params):
            return False
        key = (e['skin'],e['structure'])
        if key not in self.limits:
            # Entries remain owned and selected by the actual game. Only read
            # the bounds of the matching skin CDO for the VRT parameter.
            fields = U.get_default_object(s.structure_skin_class).get_editor_property('SkinData')
            self.limits[key] = max([len(q.variants) for q in fields if s.has_structure_tag(q.tag)] or [0])
        return int(match[1]) <= self.limits[key]

    def start(self, label='menu', ids=None, delay=.40):
        self.guard()
        if not re.fullmatch(r'[A-Za-z0-9_-]+', label) or label=='native':
            raise ValueError('仅可写入独立的补应用记录')
        if hasattr(builtins,MARKER) or not (self.folder/'snapshot-native.json').is_file():
            raise RuntimeError('需要先保存未干预的实测记录，且同一时间只能有一项试验')
        self.log = self.folder/('menu-'+label+'.json')
        if self.log.exists():
            raise FileExistsError(self.log)
        self.limits = {}
        self.queue, self.history, self.omitted = [], [], []
        for i,(s,e) in self.pairs.items():
            if (ids is not None and i not in ids) or not e['skinData'].get('stringParams'):
                continue
            if self.matches(s,e) and list(s.skin_persistent_data.string_params)==e['skinData']['stringParams']:
                continue
            if not self.eligible(i):
                self.omitted.append(i)
                continue
            self.queue.append(i)
        self.label, self.delay = label, max(float(delay),.1)
        self.next = self.begin = time.monotonic()
        self.status('running')
        setattr(builtins,MARKER,self)
        self.handle=U.register_slate_post_tick_callback(self.tick)
        return dict(planned=len(self.queue), omitted=len(self.omitted))

    def status(self, state, error=''):
        out=dict(state=state, seconds=round(time.monotonic()-self.begin,1), sent=len(self.history),
                 pending=len(self.queue), skipped=self.omitted, errors=error, interval=self.delay,
                 immediate=sum(int(o[1]) for o in self.history))
        if state!='running':
            out['entries']=self.history
        store(self.log, out)

    def finish(self, state, error=''):
        U.unregister_slate_post_tick_callback(self.handle)
        delattr(builtins,MARKER)
        self.status(state, error)

    def tick(self, dt):
        try:
            if time.monotonic()<self.next:
                return
            self.guard()
            if (self.folder/'cancel-follow').exists() or (self.folder/'cancel').exists():
                return self.finish('cancelled')
            if not self.queue:
                self.snapshot(self.label)
                return self.finish('complete')
            i = self.queue.pop(0)
            s,e = self.pairs[i]
            if (not self.ops.is_valid(s) or not s.has_authority() or s.get_world()!=self.w
                    or s.targeting_team!=self.pawn.targeting_team or not self.eligible(i)):
                raise RuntimeError('目标已发生变化，停止诊断')
            msg = U.SkinNetMessageParams()
            msg.string_params = e['skinData']['stringParams']
            # Same order as the DevKit skin menu, with the saved template value.
            self.pc.server_structure_skin_net_message(s,'UpdateVariant',msg)
            self.pc.server_structure_set_skin_persistent_data(s,msg)
            ok = list(s.skin_persistent_data.string_params)==e['skinData']['stringParams']
            self.history.append((i,ok,round(time.monotonic()-self.begin,3)))
            if len(self.history)%12==0:
                self.status('running')
            self.next = time.monotonic()+(self.delay if self.queue else 5.)
        except Exception:
            self.finish('error',traceback.format_exc()[-630:])
