"""Evaluate after the isolated study modules, only in a *separate* experiment.

Placement and skin identity must already have succeeded through the stock hammer.
Use the same two variant operations as the existing TestMapArea appearance check.
Only the originally requested Dreamhouse VRT is eligible, with the same owner,
team, class, true built index, live entity, allowed access and variant bounds.
The client here is the local authoritative PIE player. Never run in a live game.
"""
from collections import deque


class CopyExperiment(RoseTrial):
    matches = staticmethod(SkinProbe.matches)
    eligible = SkinProbe.eligible

    def position_player(self):
        self.check_world()
        super().position_player()
        self.record['copyEvents'] = []
        self.pairs, self.limits = {}, {}
        self.pending = deque()
        self.not_before = 0.
        self.max_pending = 0

    def record_order(self):
        first = len(self.record.get('builtOrder', []))
        super().record_order()
        if not self.ops.is_valid(self.tool):
            return
        built = list(self.tool.built_indices)
        actual = self.tool.built_structures
        for b in range(first, len(built)):
            upload = built[b]
            j = self.mapping[upload]
            i, e = self.plan['ids'][j], self.rows[j]
            s = actual[upload] if upload in actual else None
            route = self.routes[i]
            if (route['stage'] != self.stage+1 or i in self.pairs or not self.ops.is_valid(s)
                    or path(s.get_class()) != e['structure'] or s.get_world() != self.world
                    or (path(s.structure_skin_class) or 'None') != e['skin']
                    or route['args'] != e['skinData']['stringParams']):
                raise RuntimeError(f'施工实体与 C++ 记录不同 #{i}')
            self.pairs[i] = s,e
            if e['skin'] != 'None':
                self.pending.append((i,b,upload,int(s.structure_id)))
        self.max_pending = max(len(self.pending),self.max_pending)

    def apply_one(self):
        self.check_world()
        if (not self.pending or not self.ops.is_valid(self.tool) or self.payload.get('skinExperiment')!='build-copy'
                or G.get_global_time_dilation(self.world)!=8. or not self.pc.is_local_controller()):
            raise RuntimeError('仅允许当前独立的编辑器辅助试验')
        i,b,upload,sid = self.pending[0]
        s,e = self.pairs[i]
        entities = self.tool.built_structures
        if (upload not in entities or entities[upload] != s or not self.ops.is_valid(s)
                or sid!=int(s.structure_id) or s.get_world()!=self.world or not s.has_authority()
                or s.targeting_team!=self.pawn.targeting_team or not s.allow_structure_access(self.pc)
                or not self.eligible(i) or not self.preview.setting_auto_build_apply_variant):
            raise RuntimeError(f'实体、适用范围或访问条件不符 #{i}')
        current = list(s.skin_persistent_data.string_params)
        args = self.routes[i]['args']
        if current and current!=args:
            raise RuntimeError(f'已有其他变体，停止 #{i}')
        if not current:
            msg = U.SkinNetMessageParams()
            msg.string_params = args
            self.pc.server_structure_skin_net_message(s,'UpdateVariant',msg)
            self.pc.server_structure_set_skin_persistent_data(s,msg)
        after = list(s.skin_persistent_data.string_params)
        if after!=args:
            raise RuntimeError(f'编辑器未写回预期参数 #{i}，保留现场，不重复提交')
        t = G.get_time_seconds(self.world)
        self.record['copyEvents'].append(dict(id=i, structureId=sid, stage=self.stage+1, built=b,
                                              upload=upload, planned=self.routes[i]['built'], prior=current,
                                              applied=after, sent=not current, at=round(time.time()-self.record['started'],4),
                                              world=t))
        self.pending.popleft()
        self.not_before = t+.41

    def tick(self, dt):
        if (getattr(self, 'pending', None) and not self.progress['done'] and not (self.folder/'cancel').exists()):
            try:
                self.check_world()
                if G.get_time_seconds(self.world)>=self.not_before:
                    self.apply_one()
            except Exception as exc:
                self.payload['exception'] = traceback.format_exc()
                return self.finish('error', str(exc)[:315])
        return super().tick(dt)

    def inspect(self):
        self.record_order()
        if self.pending or G.get_time_seconds(self.world)<self.not_before+1.:
            return self.proceed(self.inspect,.12)
        self.record['maxPending']=self.max_pending
        super().inspect()


def launch_copy(ops,folder,digest):
    if hasattr(builtins,MARKER) or hasattr(builtins,'ark_architect_appearance_trial_58'):
        raise ValueError('已有操作')
    job=json.loads((folder/'job.json').read_text('utf-8-sig'))
    routes=json.loads((folder/'cpp-plan.json').read_text('utf-8-sig'))
    if (job.get('experiment')!='build-copy' or signature(job)!=digest or job.get('cppDigest')!=signature(routes)
            or signature(job['parts'])!=STOCK or not job.get('dreamhouse') or job.get('ledge')
            or job.get('labSpeed')!='quick' or job.get('how')!=['build','build']
            or job.get('anchors')!=[0,7] or len(routes)!=2148 or job.get('waves') or job.get('supplies')):
        raise ValueError('实验只接受原始的双锤、四系列原稿和核过的参数表')
    trial=CopyExperiment(ops, folder, False)
    trial.check_world()
    if not trial.pc.is_local_controller() or not trial.payload['engine'].startswith('5.8.'):
        raise RuntimeError('不是本机独立 5.8 编辑器的玩家')
    trial.routes=routes
    trial.payload['skinExperiment']='build-copy'
    trial.payload['detail']='外部 C++ 参数复制实验，与纯模板结果分开'
    trial.handle=U.register_slate_post_tick_callback(trial.tick)
    setattr(builtins,MARKER,trial)
    return dict(pid=os.getpid(),world=path(trial.world),experiment=trial.payload['skinExperiment'])
