"""Reproduce the stock T-only control, never supply unavailable cosmetics.

Only the two fixed inputs are supported. No external code, template-sourced
commands, entitlement changes or actor modifications are accepted. No editor
starts unless --run is given. Use the game to verify the extra menu options.
"""

from pathlib import Path
import argparse
import time

if __package__:
    from . import finish_plan as plan, rose_study as base
else:
    import finish_plan as plan
    import rose_study as base


def script(job, capture=False):
    if capture:
        modules = ("cosmetic_trial.py", "finish_capture_pie.py")
        code = "ns['capture_finish'](ops,folder)"
    else:
        modules = (
            "verdict.py",
            "scene.py",
            "rose_sequence.py",
            "finish_sequence.py",
            "rose_study_pie.py",
            "finish_route_pie.py",
        )
        digest = plan.rose.signature(job)
        code = f"ns['launch_finish'](ops,folder,{digest!r})"
    return f"""module=Path({str(base.MODULE)!r})
ns={{}}
for f in {modules!r}:
    exec(compile((module/f).read_text('utf8'),f,'exec'),ns)
RESULT={code}
"""


class FinishWorker(base.StudyWorker):
    def run(self):
        self.status("launch", "正在启动仅选模板皮肤的独立对照组")
        if self.send(script(self.job))["pid"] != self.proc.pid:
            raise RuntimeError("实验进程不符")
        deadline = time.monotonic() + self.total * 3 + 180 * len(self.job["parts"])
        while not self.scene.exists():
            self.check()
            if time.monotonic() > deadline:
                self.cancel.touch()
                raise TimeoutError("完工选肤测试超时")
            time.sleep(0.8)
        self.summary = base.write_summary(self.folder)
        if not self.summary["verified"] or self.cancel.exists():
            return
        self.status("variants", "读取现场模型与模板锤保存参数")
        result = self.send(script(self.job, True))
        if result["rechecked"] != self.total or result["same"] != self.total:
            raise RuntimeError("回存取样不等于实测外观状态，请查 readback-native.json")
        self.info["sampled"] = result["same"]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("plan", choices=["mini", "palace"])
    cli.add_argument("--original", type=Path, default=base.DEFAULT_PAIR)
    cli.add_argument(
        "--output", type=Path, help="New per-run directory. Never use a save directory."
    )
    cli.add_argument(
        "--run",
        action="store_true",
        help="Start an isolated private 5.8 PIE with the installed cosmetic",
    )
    args = cli.parse_args()
    folder = args.output.resolve() if args.output else None
    source = base.pristine(args.original)
    build, count = (plan.miniature, 18) if args.plan == "mini" else (plan.tiers, 2148)
    job = build(source, folder.name if folder else "dry-run")
    # The historical mini was made in an already mounted editor.
    job["dreamhouse"] = True
    if base.validate(job) != count:
        cli.error("模板数量变化")
    print(args.plan, [len(p["ids"]) for p in job["parts"]], plan.rose.signature(job))
    if not args.run:
        return 0
    if not folder or folder.exists():
        cli.error("--run requires a new --output directory")
    folder.mkdir(parents=True)
    base.dump(folder / "source-job.json", source)
    base.dump(folder / "job.json", job)
    return FinishWorker(folder, source, job, False).execute()


if __name__ == "__main__":
    raise SystemExit(main())
