"""Run stock Rose research in a new private DevKit 5.8 world, independently of the desktop UI.

Default action is to validate and print the plan. --run starts the existing
isolated worker. The optional wheel study always follows the native snapshot.
"""
from pathlib import Path
import argparse
import time

if __package__:
    from . import rose_research as study
    from .worker import Worker, MODULE, load, dump, validate, write_summary
else:
    import rose_research as study
    from worker import Worker, MODULE, load, dump, validate, write_summary


PLANS = dict(original=study.source_pair, garden=study.garden_pair, lights=study.lighting_pair, five=study.compact_five,
             facade=study.facade_pair, frame=study.frame_pair, masonry=study.masonry_pair,
             turned4=study.turned_four, turned2=study.turned_pair)
DEFAULT_PAIR = MODULE.parents[1]/'outputs'/'方舟工坊实测'/'绯蔷宫'


def pristine(folder):
    job = dict(id='source', parts=[], ledge=False, snapTest=True)
    start = 0
    for name in ('01-base.json', '02-part.json'):
        tpl = load(folder/name)
        end = start + len(tpl['entries'])
        job['parts'].append(dict(template=tpl, ids=list(range(start, end))))
        start = end
    study.original(job)
    return job


def editor_start(plan):
    """Only a digest crosses into the script. No names or asset data are executable."""
    digest = study.rose.signature(plan)
    return f"""module=Path({str(MODULE)!r})
ns={{}}
for f in ('verdict.py','scene.py','rose_sequence.py','finish_sequence.py','rose_study_pie.py'):
    exec(compile((module/f).read_text('utf-8'),f,'exec'),ns)
RESULT=ns['launch_study'](ops,folder,{digest!r})
"""


def observe_editor(wheel=False, rate=1):
    source = f"""module=Path({str(MODULE)!r})
ns={{}}
exec(compile((module/'cosmetic_trial.py').read_text('utf-8'),'cosmetic_trial.py','exec'),ns)
observed=ns['Trial'](ops,folder)
"""
    if not wheel:
        return source+"RESULT=observed.snapshot('native')\n"
    if type(rate) is not int or rate not in (1, 2, 4, 6, 8):
        raise ValueError('不支持的轮盘试验速度')
    return source+f"""exec(compile((module/'rose_wheel.py').read_text('utf8'),'rose_wheel.py','exec'),ns)
RESULT=ns['WheelStudy'](observed,'wheel',rate={rate}).progress
"""


class StudyWorker(Worker):
    def __init__(self, target, source, plan, wheel):
        super().__init__(target)
        self.source = source
        self.job = plan
        self.wheel = wheel

    def send(self, code):
        self.assert_owner()
        return self.server.t_run_python(code=self.code(playing=True)+code, timeout_s=240)['result']

    def run(self):
        folder = self.folder
        self.status('launch', '正在启动绯蔷宫的独立对照试验')
        if self.send(editor_start(self.job))['pid'] != self.proc.pid:
            raise RuntimeError('试验会话不匹配')
        limit = time.monotonic()+self.total*3+180*len(self.job['parts'])
        while not self.scene.exists():
            self.check()
            if time.monotonic() > limit:
                self.cancel.touch()
                raise TimeoutError('超出本次建造的最长等待时间')
            time.sleep(.8)
        self.summary = write_summary(folder)
        if not self.summary['verified'] or self.cancel.exists():
            return
        study.check_build(self.source, self.job, load(self.scene))
        self.status('variants', '保存未做任何补选的原生皮肤和场景记录')
        summary = dict(native=self.send(observe_editor()))
        dump(folder/'skin-steps.json', summary)
        if not self.wheel or self.cancel.exists():
            return
        self.status('variants', '独立试验中，逐件核对皮肤轮盘选项')
        rate = 8 if self.job.get('labSpeed') == 'quick' else 1
        summary['wheelStart'] = self.send(observe_editor(True, rate))
        end = time.monotonic() + 300 + summary['wheelStart']['expectedSteps']*.6
        while True:
            self.check()
            if time.monotonic() > end:
                self.cancel.touch()
                raise TimeoutError('轮盘试验超时')
            time.sleep(1)
            progress = load(folder/'wheel-progress.json')
            if progress['state'] == 'running':
                continue
            summary['wheelEnd'] = progress
            dump(folder/'skin-steps.json', summary)
            if progress['state'] != 'done':
                raise RuntimeError(progress.get('reason') or '轮盘试验终止')
            return


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plan', choices=PLANS)
    parser.add_argument('--original', type=Path, default=DEFAULT_PAIR)
    parser.add_argument('--output', type=Path, help='New private trial folder. Never use a save folder.')
    parser.add_argument('--run', action='store_true', help='Launch one private editor after validation')
    parser.add_argument('--wheel', action='store_true', help='Also study the visible wheel in PIE after saving the result')
    parser.add_argument('--pace', choices=('quick', 'stock'), default='quick',
                        help='Quick runs the isolated world at 8x during the test. Hammer settings stay intact.')
    args = parser.parse_args()
    source = pristine(args.original)
    target = args.output.resolve() if args.output else None
    job = PLANS[args.plan](source, target.name if target else 'dry-run')
    job['labSpeed'] = args.pace
    if validate(job) != 2148:
        parser.error('工程件数不符')
    print(args.plan, [(p['ids'][0], len(p['ids'])) for p in job['parts']], study.rose.signature(job))
    if not args.run:
        return 0
    if target is None or target.exists():
        parser.error('--run requires a new --output folder')
    target.mkdir(parents=True)
    dump(target/'source-job.json', source)
    dump(target/'job.json', job)
    return StudyWorker(target, source, job, args.wheel).execute()


if __name__ == '__main__':
    raise SystemExit(main())
