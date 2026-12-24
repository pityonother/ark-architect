"""Run one desktop request in a fresh local 5.8 TestMapArea. No commands come from a template."""
from pathlib import Path
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import traceback

MODULE = Path(__file__).resolve().parent
sys.path.insert(0, str(MODULE))
from report import dump, load, validate, write_summary

EDITOR_NAME = 'ShooterGameEditor.exe'
SERVER = Path(os.environ.get('ARK_ARCHITECT_CONNECTOR') or
              Path.home()/'Documents/Codex/ark_tools/ark_mcp').resolve()
ARGS = ['ShooterGame','/Game/Maps/TestMapArea','-Installed','-ForceLocalDDC','-AllowPCG',
        '-ddc=NoZenLocalFallback','-DontBuildEditorGrass',
        '-NetDriverOverrides=/Script/OnlineSubsystemUtils.IpNetDriver','-NoSplash','-NoSound',
        '-NoRestoreOpenAssetTabs','-NoSaveConfig','-NoP4','-unattended']


class Cancelled(Exception):
    pass


def occupied():
    tasklist = Path(os.environ['SystemRoot'])/'System32/tasklist.exe'
    out = subprocess.check_output([str(tasklist),'/FI','IMAGENAME eq '+EDITOR_NAME,'/FO','CSV','/NH'],
                                  timeout=12, creationflags=subprocess.CREATE_NO_WINDOW)
    return b'"shootergameeditor.exe"' in out.lower()


def locate():
    if not (SERVER/'server.py').is_file() or not (SERVER/'devkit_connection.py').is_file():
        raise FileNotFoundError('未找到本机 ark-blueprint 5.8 连接工具，请检查 ARK_ARCHITECT_CONNECTOR')
    sys.path.insert(0,str(SERVER))
    import server
    if not server.CFG['allow_run_python'] or server.CFG['project_name'] != 'ShooterGame':
        raise RuntimeError('请检查本机连接工具的项目名称与 Python 执行设置')
    for project in server.devkits.allowed_projects(server.CFG):
        kit = project.parents[1]
        version = server.devkits.installed_version(kit)
        exe = kit/'Engine/Binaries/Win64'/EDITOR_NAME
        if (server.devkits.matches(version,('5.8',)) and exe.is_file()
                and (kit/server.devkits.PLUGIN).is_file() and project.is_dir()):
            return server,project,exe,version
    raise RuntimeError('本机连接工具未找到版本为 5.8 的 ARK DevKit 安装')


def engine_activity(chunk):
    """Describe fresh log evidence only. Never infer a collision from idle time."""
    vram = re.findall(rb'LogD3D12RHI: Warning: Video memory usage is overbudget by ([0-9]{1,7}) MB',chunk)
    if vram and int(vram[-1]) > 0:
        return ('DevKit 报告显存超出预算 %d MB，施工和皮肤加载可能变慢。'
                '可稍后再运行其他占用显存的程序。' % int(vram[-1]))
    if any(k in chunk for k in (b'LogSkeletalMesh:', b'LogStaticMesh:', b'LogAnimationCompression:')):
        return 'DevKit 日志显示正在处理模型或动作资源'
    if b'LogNiagara:' in chunk:
        return 'DevKit 日志显示正在处理粒子特效'
    if b'LogTexture:' in chunk or b'LogShaderCompilers:' in chunk:
        return 'DevKit 日志显示正在处理贴图或着色器'
    if b'LogStreaming:' in chunk or b'LogLinker:' in chunk:
        return 'DevKit 正在读取关联资源'
    return ''


class Worker:
    def __init__(self, folder):
        self.folder = folder.resolve()
        self.started = time.time()
        self.proc = self.server = self.play = self.config = self.baseline = None
        self.cosmetics = None
        self.sequence = False
        self.log = self.folder/'adk.log'
        self.cancel = self.folder/'cancel'
        self.scene = self.folder/'scene.json'
        self.info = dict(started=self.started, workerPid=os.getpid(), done=False, job=self.folder.name)
        self.warnings = []

    def status(self, phase, message, **props):
        self.info.update(phase=phase, message=message, updated=time.time(), warnings=self.warnings, **props)
        dump(self.folder/'worker.json', self.info)

    def check(self):
        if self.proc and self.proc.poll() is not None:
            raise RuntimeError('测试编辑器提前退出。详细信息请查看本次 adk.log')

    def start(self):
        self.status('checking','正在检查本机连接工具、测试场地和模板分段')
        job = load(self.folder/'job.json')
        self.total = validate(job)
        if job['id']!=self.folder.name or self.scene.exists():
            raise ValueError('仅能启动一份全新的验证任务')
        if job.get('roseSequence') is True:
            from rose_sequence import prepare
            converted = prepare(job)
            if validate(converted) != self.total:
                raise ValueError('分段件数与原稿不符')
            dump(self.folder/'source-job.json', job)
            job = converted
            dump(self.folder/'job.json', job)
            self.sequence = True
            self.info['roseSequence'] = True
            self.info['roseCompact'] = bool(job.get('roseCompact'))
        self.info.update(total=self.total,stageCount=len(job['parts']),fingerprint=job.get('fingerprint',''),
                         name=job['parts'][0]['template']['name'],ledge=job.get('ledge',False))
        self.server,project,exe,version = locate()
        if occupied():
            raise RuntimeError('检测到已有 DevKit 会话。已保留现场，待关闭该会话后可重新验证。')
        if self.cancel.exists():
            raise Cancelled
        # The workstation's configured callback port may be occupied or
        # excluded by Windows. Use a loopback port for this child process only.
        with socket.socket() as listener:
            listener.bind(('127.0.0.1',0))
            self.server.CFG['command_endpoint']=list(listener.getsockname())
        flags=[]
        if job.get('dreamhouse') is True:
            from dreamhouse import LocalCosmetics
            if not any(e.get('skinId')==1375642 for p in job['parts'] for e in p['template']['entries']):
                raise ValueError('本次模板未使用 Dreamhouse 外观')
            self.status('checking','正在核验本机 Deluxe Dreamhouse 9404233，并准备隔离挂载')
            self.cosmetics=LocalCosmetics()
            flags=self.cosmetics.flags()
        self.config = project/'Saved/Config/WindowsEditor/EditorPerProjectUserSettings.ini'
        private_settings=self.folder/'EditorPerProjectUserSettings.ini'
        if self.config.is_file():
            self.baseline = self.config.read_bytes()
            (self.folder/'playsettings-prior.ini').write_bytes(self.baseline)
            private_settings.write_bytes(self.baseline)
        self.status('boot','正在启动独立的 DevKit，冷启动需要几分钟',version=version)
        startup = subprocess.STARTUPINFO()
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow = subprocess.SW_HIDE
        cmd = (subprocess.list2cmdline([str(exe), *ARGS])+' -ABSLOG="'+str(self.log)+'"'
               +' -EditorPerProjectUserSettingsIni="'+str(private_settings)+'"')
        if flags:
            cmd+=' '+' '.join(flags)
        self.proc = subprocess.Popen(cmd, cwd=exe.parent, startupinfo=startup,
                                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        self.info['editorPid']=self.proc.pid
        os.environ.update(ARKMCP_EDITOR_PID=str(self.proc.pid),ARKMCP_PROJECT_ROOT=str(project))
        self.status('boot','准备 TestMapArea 和引擎资源，首次启动可能较慢')
        deadline = time.monotonic()+1200
        offset = 0
        buf = b''
        while time.monotonic()<deadline:
            self.check()
            if self.log.is_file():
                with self.log.open('rb') as src:
                    src.seek(offset)
                    chunk = src.read()
                    offset = src.tell()
                buf = buf[-300:]+chunk
                if b'LogLoad: (Engine Initialization) Total time' in buf:
                    break
                if self.cancel.exists() and self.info['phase']!='cancelling':
                    self.status('cancelling','已取消，将在引擎完成初始化后安全关闭')
                elif b'Engine is initialized' in buf and not self.cancel.exists():
                    self.status('map','引擎已启动，正在加载测试地图')
            time.sleep(1)
        else:
            raise TimeoutError('启动超过 20 分钟，未强制结束编辑器。请检查本机验证日志')
        self.status('connect','正在核对本机进程、工程路径和引擎版本')
        for turn in range(4):
            self.check()
            try:
                self.assert_owner()
                break
            except Exception:
                if turn==3:
                    raise
                self.server.EDITOR.close()
                time.sleep(2)
        if self.cancel.exists():
            raise Cancelled
        if self.cosmetics:
            self.cosmetics.register(self)
            if self.cancel.exists():
                raise Cancelled
        self.status('play','正在启动单机 PIE，等待角色和游戏规则就绪')
        self.play = True
        ans = self.server.t_pie_start(mode='standalone',wait_s=250)
        if not ans.get('ready'):
            raise RuntimeError('本机 PIE 测试角色尚未就绪')
        if self.cancel.exists():
            raise Cancelled

    def assert_owner(self):
        status = self.server.t_editor_status()
        identity = status['session']
        if (identity['pid'] != self.proc.pid or Path(identity['log_file']).resolve()!=self.log
                or status['connectionTool']['supportedEngines']!=['5.8']
                or not status['engine'].startswith('5.8.')):
            raise RuntimeError('连接对象不是本次任务启动的 UE 5.8 编辑器')
        return status

    def code(self,playing=False):
        # Never embed user-controlled JSON into executable source.
        # In PIE the editor-only world accessor can be null. Pin the correct
        # world for the current lifecycle phase instead of dereferencing it.
        method='get_game_world' if playing else 'get_editor_world'
        world='/Game/Maps/'+('UEDPIE_0_' if playing else '')+'TestMapArea.TestMapArea'
        return f"""import os, unreal
from pathlib import Path
assert os.getpid()=={int(self.proc.pid)}
folder=Path({str(self.folder)!r})
assert str(folder).replace(chr(92),'/').casefold() in unreal.SystemLibrary.get_command_line().replace(chr(92),'/').casefold()
owned_world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).{method}()
assert owned_world and owned_world.get_path_name()=={world!r}, '无法核对当前验证地图'
"""

    def run(self):
        self.status('launch','正在交给角色手中的原版模板锤')
        modules = ('verdict.py', 'scene.py')
        entry = 'launch'
        if self.sequence:
            modules += ('rose_sequence.py', 'finish_sequence.py')
            entry = 'launch_sequence'
        source = self.code(playing=True)+f"""module=Path({str(MODULE)!r})
ns={{}}
for f in {modules!r}:
    exec(compile((module/f).read_text('utf-8'),f,'exec'),ns)
RESULT=ns[{entry!r}](ops,folder)
"""
        result = self.server.t_run_python(code=source,timeout_s=180)['result']
        if result['pid']!=self.proc.pid:
            raise RuntimeError('场景回传的进程编号有误')
        self.status('scene','游戏已接手本次自动施工')
        deadline = time.monotonic()+max(480,180*self.info['stageCount']+3*self.total)
        last = None
        changed = time.monotonic()
        cursor = self.log.stat().st_size
        activity = ''
        latest = 0.
        while not self.scene.exists():
            self.check()
            now = time.monotonic()
            if now>deadline:
                self.cancel.touch()
                raise TimeoutError('场景超过预期最长时间，保留最后的施工记录')
            try:
                progress = load(self.folder/'progress.json')
                key = (progress.get('stage'),progress.get('built'),progress.get('phase'),progress.get('applied'))
                if key!=last:
                    last,changed,activity = key,now,''
                with self.log.open('rb') as stream:
                    stream.seek(max(cursor,stream.seek(0,2)-65536))
                    sample = engine_activity(stream.read(65536))
                    cursor = stream.tell()
                if sample:
                    activity,latest=sample,now
                hint = ''
                if now-changed>=8:
                    hint = activity if activity and now-latest<12 else '暂时没有新进度，等待引擎回报或下一次放置检查'
                if hint!=self.info.get('waitReason',''):
                    self.status('scene','游戏已接手本次自动施工',waitReason=hint)
            except (OSError,ValueError):
                pass  # A missing telemetry sample has no bearing on the test.
            time.sleep(.65)
        self.summary=write_summary(self.folder)
        if self.cosmetics and self.summary['verified'] and not self.cancel.exists():
            try:
                if self.sequence:
                    from rose_sequence import verify_finished
                    verify_finished(self,MODULE,load,dump)
                else:
                    self.cosmetics.follow(self,MODULE,load,dump)
            except Exception as exc:
                traceback.print_exc()
                note = '完工外观核对未完成。' if self.sequence else '独立变体试验未完成。'
                self.warnings.append('原生施工结果已保留，'+note+str(exc)[:180])

    def close(self):
        if not self.proc:
            return
        self.status('closing','已记录施工结果，正在恢复 PIE 设置并关闭独立测试场景')
        try:
            if self.proc.poll() is None:
                self.assert_owner()
                if self.play:
                    s = self.server.t_pie_status()
                    if s.get('playing') and not s.get('startedByTool'):
                        raise RuntimeError('检测到其他游戏会话')
                    if s.get('startedByTool'):
                        restored = self.server.t_pie_stop(wait_s=45)
                        if not restored.get('restored') or restored.get('newDirtyMaps'):
                            raise RuntimeError('未确认 PIE 设置已还原或检测到地图修改')
                self.assert_owner()
                exit_code = self.code()+"""s=ops.editor_status()
assert not s['playing'] and not s['dirtyContent'] and not s['dirtyMaps'] and not s['activeScenarios']
unreal.SystemLibrary.quit_editor()
"""
                self.server.t_run_python(code=exit_code,timeout_s=45)
                self.proc.wait(timeout=180)
        except Exception as exc:
            traceback.print_exc()
            if self.proc.poll() is None:
                self.warnings.append('未能确认安全关闭，保留测试编辑器供查看。'+str(exc)[:150])
        finally:
            self.server.EDITOR.close()
        if self.proc.poll() is not None and self.baseline is not None:
            # PIE settings are restored by the connector. Never overwrite subsequent
            # user settings with an old full-file copy.
            same = self.config.is_file() and self.config.read_bytes()==self.baseline
            self.info['configUnchanged'] = same
            if not same:
                self.warnings.append('编辑器配置发生变化，启动前的副本保存在本任务目录')
        self.info['editorExited'] = self.proc.poll() is not None

    def execute(self):
        import msvcrt
        self.lock = None
        state, message = 'error','验证未能完成'
        try:
            # Prevent two independently launched workshop processes from racing.
            path = Path(tempfile.gettempdir())/'ARK-Architect-PIE-58.lock'
            self.lock = path.open('a+b')
            self.lock.seek(0)
            try:
                msvcrt.locking(self.lock.fileno(),msvcrt.LK_NBLCK,1)
            except OSError:
                raise RuntimeError('另一个工坊正在验证，未启动第二个编辑器')
            self.start()
            self.run()
            state,message = self.summary['state'],self.summary['detail']
            if state in ('complete', 'partial') and self.scene.exists():
                try:
                    from placement_log import publish, other_skin_parameters
                    log_path = publish(self.folder, self.warnings)
                    self.info['placementLog'] = log_path.name
                    details = other_skin_parameters(log_path)
                    if details['checked']:
                        self.summary['otherSkinParameters'] = details
                        dump(self.folder/'summary.json', self.summary)
                except Exception as exc:
                    traceback.print_exc()
                    self.warnings.append('保留现场记录，逐件索引生成失败。'+str(exc)[:180])
        except Cancelled:
            state,message='cancelled','已取消，尚未施工'
        except Exception as exc:
            traceback.print_exc()
            message = str(exc).partition('Traceback (most recent call last)')[0].strip()[:320] or type(exc).__name__
        finally:
            try:
                self.close()
            except Exception as exc:
                traceback.print_exc()
                self.warnings.append('退出测试时遇到问题。'+str(exc)[:150])
            if self.cosmetics and (not self.proc or self.proc.poll() is not None):
                try:
                    self.cosmetics.cleanup()
                except OSError:
                    self.warnings.append('挂载副本暂时被占用，保留于 '+str(self.cosmetics.mount))
            if self.lock:
                self.lock.close()
            self.status(state,message,done=True,finished=time.time())
        return 0 if state in ('complete','partial','cancelled') else 1


if __name__=='__main__':
    path=Path(sys.argv[1]).resolve(strict=True)
    if not (path/'job.json').is_file() or (path/'worker.json').exists():
        sys.exit(2)
    with (path/'worker.log').open('x',encoding='utf-8',buffering=1) as stream:
        sys.stdout=sys.stderr=stream
        sys.exit(Worker(path).execute())
