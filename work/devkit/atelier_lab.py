"""Local DevKit 5.8.3 replay of the Atelier pilot or the two-hammer Rose Palace.

Usage: python -B work/devkit/atelier_lab.py [--palace] [--check]
--check regenerates the selected plan offline without opening or contacting an editor.
Requires the previously authored /ArchitectAtelier plugin and two local provider versions.
Only runs in a dedicated process. Does not save the base map, change entitlements or publish.
"""

import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time

from atelier_plan import both_sources
from atelier_verify import analyze
from dreamhouse import LocalCosmetics, source_dir, DIGESTS, PACK
import worker

HERE = Path(__file__).resolve().parent
INDEX = HERE.parent / "output/skins/index/registrations.json"
OUT = HERE.parent / "output/unified/replay"
# rose_sequence.signature(job) of the measured rose1/pair1 run, including both parts.
PALACE_DIGEST = "db140131e9725fca5b57805816d7cbb2abcca5ea332ad9259a17e48d25828b23"
SPROUT = "SkinKAWGreenHousepakchunk0-Windows"
DIGESTS2 = {
    "pak": "358fba500f15fd992dee863993e29578fb63818a741c17762c4fba3db7ba5c79",
    "ucas": "f6e0ddb24b04a172274e95f41d0e3048b6ce7b8fb10669a50fdb89c3cfb7a44d",
    "utoc": "7c847ca255242bcb18af42883a70f5c7b3c5dd308c6492e5894fadf001b7f05a",
}
PGD = "/ArchitectAtelier/PrimalGameData_BP_ArchitectAtelier.PrimalGameData_BP_ArchitectAtelier_C"
MOUNT = """
for provider in ('DollhouseDeluxe','SkinKAWGreenHouse'):
    unreal.SystemLibrary.execute_console_command(owned_world,'PackageName.RegisterMountPoint /'+provider+'/ ../../../ShooterGame/Mods/'+provider+'/Content/')
ws=unreal.GameplayStatics.get_actor_of_class(owned_world,unreal.WorldSettings)
assert not unreal.EditorLoadingAndSavingUtils.get_dirty_map_packages()
assert ws.get_editor_property('PrimalGameDataOverride') is None
pgd=unreal.load_class(None,pgd_name)
assert pgd
ws.set_editor_property('PrimalGameDataOverride',pgd)
RESULT=pgd.get_path_name()
"""
RESET = """
s=ops.editor_status()
assert not s['playing'] and not s['dirtyContent'] and not s['activeScenarios']
assert s['dirtyMaps']==['/Game/Maps/TestMapArea']
ws=unreal.GameplayStatics.get_actor_of_class(owned_world,unreal.WorldSettings)
assert ws.get_editor_property('PrimalGameDataOverride').get_path_name()==pgd_name
ws.set_editor_property('PrimalGameDataOverride',None)
unreal.EditorLoadingAndSavingUtils.load_map('/Game/Maps/TestMapArea')
RESULT=ops.editor_status()['dirtyMaps']
"""


def launch_script(palace=False):
    if palace:
        modules = (
            "verdict.py",
            "scene.py",
            "rose_sequence.py",
            "finish_sequence.py",
            "rose_study_pie.py",
            "atelier_palace_pie.py",
        )
        entrypoint = f"ns['launch_palace'](ops,folder/'pair1',{PALACE_DIGEST!r})"
    else:
        modules = ("verdict.py", "scene.py", "finish_sequence.py", "unified_hammer.py")
        entrypoint = (
            "ns['launch_unified'](ops,folder/'both',folder/'model.json',photo='wide')"
        )
    return f"""
ns={{}}
for name in {modules!r}:
    exec(compile((module/name).read_text('utf-8-sig'),name,'exec'),ns)
gd=unreal.PrimalGameData.bp_get_game_data()
registered=gd.loaded_custom_cosmetic_skins
assert gd.get_class().get_path_name()==pgd_name and 2 in registered
slot=registered[2]
assert len(slot.object_skin_entries)==1
entry=slot.object_skin_entries[0].export_text()
assert 'CosmeticID=7301,' in entry and '/ArchitectAtelier/Structure_Atelier.' in entry
RESULT={entrypoint}
"""


OBSERVE = """
namespace={}
exec((module/'atelier_slots.py').read_text('utf-8-sig'),namespace)
RESULT=namespace['observe'](owned_world,folder,'both')
"""


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def providers():
    src = source_dir()
    second = src.parents[4] / "974416_9416173/SkinKAWGreenHouse/Content/Paks/Windows"
    for parent, pack, hashes in ((src, PACK, DIGESTS), (second, SPROUT, DIGESTS2)):
        for ext, value in hashes.items():
            source = parent / (pack + "." + ext)
            if not source.is_file() or digest(source) != value:
                raise ValueError(
                    "皮肤资源缺失或版本变化，未启动。请重新核对 " + str(source)
                )
    return second


def prepare_palace(folder):
    import atelier_palace
    import atelier_palace_verify
    import rose_sequence
    import rose_study

    pair = folder / "pair1"
    atelier_palace.prepare(pair)
    job = worker.load(pair / "job.json")
    if rose_sequence.signature(job) != PALACE_DIGEST:
        raise ValueError("新生成的绯蔷宫两锤计划与已验证的 pair1 不一致，未启动。")
    # The final comparison also needs the original nine-hammer actor archive.
    # Detect missing evidence before launching a dedicated editor.
    original = rose_study.study.original(rose_study.pristine(rose_study.DEFAULT_PAIR))
    atelier_palace_verify.load_baseline(atelier_palace_verify.BASELINE, original)
    return pair


def verify_palace(folder):
    import atelier_palace_verify

    report = atelier_palace_verify.analyze(folder)
    atelier_palace_verify.export(report, folder)
    print(json.dumps(report["summary"], ensure_ascii=False), flush=True)
    print("两锤逐件核对", folder / "构件核对.html", flush=True)
    if not report["passed"] or report["summary"]["passed"] != 2148:
        raise ValueError("绯蔷宫两锤检测到差异，请查看 palace-checked.json")


class Run(worker.Worker):
    def call(self, script):
        prefix = (
            self.code(playing=bool(self.play))
            + f"module=Path({str(HERE)!r})\npgd_name={PGD!r}\n"
        )
        return self.server.t_run_python(code=prefix + script, timeout_s=420)["result"]

    def launch_editor(self, exe, project, second):
        if worker.occupied():
            raise RuntimeError("保留当前 DevKit 会话，未启动复测。")
        self.cosmetics = LocalCosmetics()
        flags = self.cosmetics.flags()
        for ext, h in DIGESTS2.items():
            f = second / (SPROUT + "." + ext)
            tmp = self.cosmetics.mount / f.name
            with f.open("rb") as src, tmp.open("xb") as dst:
                shutil.copyfileobj(src, dst, 1024 * 1024)
            if digest(tmp) != h:
                raise ValueError("临时挂载副本校验失败")
        private = self.folder / "EditorPerProjectUserSettings.ini"
        ini = project / "Saved/Config/WindowsEditor/EditorPerProjectUserSettings.ini"
        if ini.is_file():
            shutil.copyfile(ini, private)
        cmd = subprocess.list2cmdline([str(exe), *worker.ARGS])
        cmd += (
            ' -ABSLOG="'
            + str(self.log)
            + '" -EditorPerProjectUserSettingsIni="'
            + str(private)
            + '"'
        )
        cmd += " -EnablePlugins=ArchitectAtelier -NoSteam -NoLiveCoding " + " ".join(
            flags
        )
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            self.server.CFG["command_endpoint"] = list(listener.getsockname())
        startup = subprocess.STARTUPINFO()
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow = subprocess.SW_HIDE
        self.proc = subprocess.Popen(
            cmd,
            cwd=exe.parent,
            startupinfo=startup,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        os.environ.update(
            ARKMCP_EDITOR_PID=str(self.proc.pid), ARKMCP_PROJECT_ROOT=str(project)
        )
        worker.dump(
            self.folder / "owner.json",
            dict(pid=self.proc.pid, mount=str(self.cosmetics.mount)),
        )
        until = time.monotonic() + 1200
        while time.monotonic() < until:
            self.check()
            if (
                self.log.is_file()
                and b"LogLoad: (Engine Initialization) Total time"
                in self.log.read_bytes()
            ):
                break
            time.sleep(3)
        else:
            raise TimeoutError("DevKit 启动超时")
        for attempt in range(4):
            try:
                self.assert_owner()
                break
            except Exception:
                if attempt == 3:
                    raise
                self.server.EDITOR.close()
                time.sleep(2)

    def trial(self, project, exe, second, spec, model, *, palace=False):
        self.folder.mkdir(parents=True, exist_ok=False)
        if palace:
            folder = prepare_palace(self.folder)
        else:
            folder = self.folder / "both"
            worker.dump(self.folder / "model.json", model)
            worker.dump(self.folder / "spec.json", spec)
        baseline = digest(project / "Content/Maps/TestMapArea.umap")
        bound = False
        try:
            print("正在启动独立 DevKit，加载两套本机外观。", flush=True)
            self.launch_editor(exe, project, second)
            print("正在载入工坊统一主题，暂时指定测试场景的游戏数据。", flush=True)
            if self.call(MOUNT) != PGD:
                raise RuntimeError("PGD")
            bound = True
            print("正在准备单人测试场景。", flush=True)
            self.play = True
            if not self.server.t_pie_start(mode="standalone", wait_s=330).get("ready"):
                raise RuntimeError("PIE")
            started = self.call(launch_script(palace))
            print(started, flush=True)
            if palace and (started["pid"] != self.proc.pid or started["count"] != 2148):
                raise RuntimeError("绯蔷宫场景回传的进程或总件数不符")
            # Keep the same time budget as the desktop worker for two large parts.
            deadline = time.monotonic() + (180 * 2 + 3 * 2148 if palace else 480)
            last = None
            while time.monotonic() < deadline:
                self.check()
                f = folder / "progress.json"
                p = worker.load(f) if f.is_file() else None
                if p:
                    if p["phase"] != last:
                        print(p["message"], flush=True)
                    last = p["phase"]
                    if p["done"]:
                        break
                time.sleep(1)
            else:
                raise TimeoutError("施工超时")
            while not (folder / "scene.json").is_file():
                self.check()
                if time.monotonic() >= deadline:
                    raise TimeoutError("未收到场景记录")
                time.sleep(0.25)
            scene = worker.load(folder / "scene.json")
            if scene["state"] != "complete":
                raise RuntimeError(scene["detail"])
            if palace:
                return verify_palace(folder)
            print("实际材质槽", self.call(OBSERVE)["slots"])
            report = analyze(folder, spec)
            worker.dump(folder / "checked.json", report)
            print(json.dumps(report["summary"], ensure_ascii=False), flush=True)
            summary = report["summary"]
            if (
                not summary["passed"]
                or summary["unique"] != 26
                or summary["total"] != 43
                or summary["meshes"] != 62
                or summary["checkedSlots"] != summary["materialSlots"]
                or summary["checkedSlots"] != 103
                or summary["matchedOverrides"] != 16
                or summary.get("parameterChecks") != 25
                or summary.get("parameterMatches") != 25
                or summary["matchedBoxes"] != 13
            ):
                raise ValueError("检测到差异，请查看 checked.json")
        finally:
            try:
                if self.proc and self.proc.poll() is None:
                    self.assert_owner()
                    if self.play and self.server.t_pie_status().get("startedByTool"):
                        r = self.server.t_pie_stop(wait_s=50)
                        if not r.get("restored") or r.get("newDirtyMaps"):
                            raise RuntimeError("检查 PIE 状态")
                        self.play = False
                    if bound and self.call(RESET):
                        raise RuntimeError("地图没有复原")
                    self.close()
                    if self.proc.poll() is None:
                        raise RuntimeError("请检查保留的独立 DevKit 进程")
            finally:
                if self.cosmetics and (not self.proc or self.proc.poll() is not None):
                    for ext in DIGESTS2:
                        (self.cosmetics.mount / (SPROUT + "." + ext)).unlink(
                            missing_ok=True
                        )
                    self.cosmetics.cleanup()
            if baseline != digest(project / "Content/Maps/TestMapArea.umap"):
                raise RuntimeError("测试地图文件已变化")
            print("复测记录", self.folder)


def main():
    p = argparse.ArgumentParser()
    p.add_argument(
        "--palace",
        action="store_true",
        help="复跑绯蔷宫 2,148 件两锤实测，默认复跑 43 件小样",
    )
    p.add_argument(
        "--check", action="store_true", help="只核对本机版本、文件和实验计划"
    )
    args = p.parse_args()
    server, project, exe, ver = worker.locate()
    if ver != "5.8.3":
        raise RuntimeError("需要重新校验版本")
    plugin = project / "Mods/ArchitectAtelier"
    cfg = json.loads((plugin / "ArchitectAtelier.uplugin").read_text("utf-8-sig"))
    if cfg.get("CreatedBy") != "ARK Architect" or cfg.get("Modules") != []:
        raise RuntimeError("实验项目不匹配")
    for name in (
        "PrimalGameData_BP_ArchitectAtelier",
        "Item_Atelier",
        "Structure_Atelier",
        "ModDataAsset_ArchitectAtelier",
    ):
        if not (plugin / "Content" / (name + ".uasset")).is_file():
            raise FileNotFoundError(name)
    second = providers()
    spec, model = (None, None) if args.palace else both_sources(INDEX)
    if args.check:
        if args.palace:
            with tempfile.TemporaryDirectory(prefix="ark-atelier-check-") as tmp:
                prepare_palace(Path(tmp))
            print(ver, "绯蔷宫两锤计划及对照档案已核对，共 2148 件。", PALACE_DIGEST)
        else:
            print(ver, "本机资源已核对，共", len(model["entries"]), "件。")
        return
    run = Run(OUT / datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    run.server = server
    run.trial(project, exe, second, spec, model, palace=args.palace)


if __name__ == "__main__":
    main()
