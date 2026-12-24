"""Private 5.8 TestMapArea session for local workshop photography. Never saves the map."""

import os
import socket
import shutil
import subprocess
import sys
import json
from pathlib import Path
import worker
import atelier_lab as lab
import dreamhouse
from types import SimpleNamespace

BASE = Path(__file__).resolve().parents[1] / "output/cq-pie"
MODULE = Path(__file__).resolve().parent
EXTRA = {
    "ElvenStructureSkins": "1376200_9464008",
    "Skins_ModernPlaster": "1176885_9403522",
    "OrientalSanctum": "1263098_9403504",
    "ArkitectsParadise": "1062233_9945812",
    "Trees": "1308587_9404131",
    "Vines": "1247925_9558097",
    "ZSJZ_skin": "1338202_10363044",
    "FACTORYHANGAR": "1336891_9403969",
    "SkinKAWGreenHouse": "974416_9416173",
}


class Studio(lab.Run):
    def launch(self):
        assert not worker.occupied()
        self.folder.mkdir(exist_ok=False, parents=True)
        local = dreamhouse.LocalCosmetics()
        opts = local.flags()
        root = dreamhouse.source_dir().parents[4]
        items = [p.name for p in local.mount.iterdir()]
        for provider, version in EXTRA.items():
            src = (
                (
                    MODULE.parents[1] / "local-data/curseforge/83374"
                    if provider == "Vines"
                    else root
                )
                / version
                / provider
                / "Content/Paks/Windows"
            )
            assert src.is_dir(), src
            for base in (
                ["pakchunk0", "pakchunk0optional"]
                if provider == "Trees"
                else ["pakchunk0"]
            ):
                for ext in ["pak", "utoc", "ucas"]:
                    file = src / (provider + base + "-Windows." + ext)
                    dest = local.mount / file.name
                    assert not dest.exists()
                    shutil.copyfile(file, dest)
                    items.append(file.name)
                    assert file.stat().st_size == dest.stat().st_size > 0
            print("staged", provider, flush=True)
        ini = (
            self.project / "Saved/Config/WindowsEditor/EditorPerProjectUserSettings.ini"
        )
        config = self.folder / ini.name
        if ini.exists():
            shutil.copyfile(ini, config)
        cmd = subprocess.list2cmdline([str(self.exe), *worker.ARGS])
        cmd += (
            f' -ABSLOG="{self.log}" -EditorPerProjectUserSettingsIni="{config}" -EnablePlugins=ArchitectAtelier -NoSteam -NoLiveCoding '
            + " ".join(opts)
        )
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = subprocess.SW_HIDE
        p = subprocess.Popen(
            cmd,
            cwd=self.exe.parent,
            startupinfo=si,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        worker.dump(
            self.folder / "owner.json",
            dict(
                pid=p.pid,
                mount=str(local.mount),
                items=items,
                map=lab.digest(self.project / "Content/Maps/TestMapArea.umap"),
            ),
        )
        print("Started", p.pid, self.folder)

    def connect(self):
        self.owner = worker.load(self.folder / "owner.json")
        self.proc = SimpleNamespace(pid=self.owner["pid"])
        os.environ.update(
            ARKMCP_EDITOR_PID=str(self.proc.pid), ARKMCP_PROJECT_ROOT=str(self.project)
        )
        with socket.socket() as ss:
            ss.bind(("127.0.0.1", 0))
            self.server.CFG["command_endpoint"] = list(ss.getsockname())
        return self.assert_owner()

    def request(self, cmd):
        if cmd == "start":
            return self.launch()
        if cmd == "cleanup":
            import tempfile

            info = worker.load(self.folder / "owner.json")
            p = Path(info["mount"]).resolve()
            assert p.parent == Path(
                tempfile.gettempdir()
            ).resolve() and p.name.startswith("ark-pie-dreamhouse-")
            assert (
                lab.digest(self.project / "Content/Maps/TestMapArea.umap")
                == info["map"]
            )
            assert not worker.occupied()
            assert {f.name for f in p.iterdir()} == set(info["items"])
            for f in p.iterdir():
                assert (
                    f.is_file()
                    and f.suffix in (".ucas", ".utoc", ".pak")
                    and not f.is_symlink()
                )
            for f in p.iterdir():
                f.unlink()
            p.rmdir()
            return "Private copies removed, test map unchanged"
        status = self.connect()
        self.play = status.get("playing")
        if cmd == "status":
            return status
        if cmd == "mount":
            assert not self.play
            return self.call(
                lab.MOUNT.replace(
                    "('DollhouseDeluxe','SkinKAWGreenHouse')",
                    repr(tuple(["DollhouseDeluxe", *EXTRA])),
                )
            )
        if cmd == "play":
            return self.server.t_pie_start(mode="standalone", wait_s=350)
        if cmd == "stop":
            assert self.play and status["pieStartedByTool"]
            return self.server.t_pie_stop(wait_s=70)
        if cmd == "shutdown":
            assert not self.play
            if status["dirtyMaps"]:
                assert not self.call(lab.RESET)
            return self.call("""s=ops.editor_status()
assert not s['dirtyMaps'] and not s['dirtyContent']
unreal.SystemLibrary.quit_editor()
RESULT='closing'""")
        if cmd in ("setup", "wrap", "capture"):
            assert self.play and status["pieStartedByTool"]
            pro = "import sys,builtins\nif str(module) not in sys.path:sys.path.insert(0,str(module))\nimport cq_set\n"
            if cmd == "setup":
                data = self.call(
                    pro
                    + "assert unreal.PrimalGameData.bp_get_game_data().get_class().get_path_name()==pgd_name\nRESULT=cq_set.setup(ops,owned_world,folder.parent)"
                )
                worker.dump(self.folder / "setup.json", data)
                return data
            if cmd == "wrap":
                return self.call(pro + "RESULT=cq_set.teardown()")
            shots = [int(k) for k in sys.argv[3:]] or [
                13,
                8,
                3,
                16,
                10,
                11,
                12,
                15,
                5,
                7,
                14,
                1,
                2,
                9,
                4,
            ]
            assert all(1 <= i <= 16 and i != 6 for i in shots)
            if len(shots) != len(set(shots)):
                raise ValueError("duplicate scene")
            for i in shots:
                if any((BASE / "photos" / f"{i:02}").glob("*.png")):
                    raise ValueError(f"Archive previous captures first for scene {i}")
            return self.call(
                pro + f"o=builtins.cqLive\nRESULT=o.start(o.run({shots!r}))"
            )
        assert cmd in ("pie", "edit") and bool(self.play) == (cmd == "pie")
        code = (
            Path(sys.argv[3]).read_text("utf-8-sig")
            if len(sys.argv) > 3
            else sys.stdin.buffer.read().decode("utf-8-sig")
        )
        return self.call(
            "import json,sys,traceback,math,time\nbase=folder.parent\nu=unreal\nworld=owned_world\nif str(module) not in sys.path:sys.path.insert(0,str(module))\n"
            + code
        )


def open_studio(run):
    assert run.isalnum()
    w = Studio(BASE / run)
    w.server, w.project, w.exe, _ = worker.locate()
    return w


if __name__ == "__main__":
    w = open_studio(sys.argv[2])
    try:
        print(json.dumps(w.request(sys.argv[1]), ensure_ascii=False, default=str))
    finally:
        w.server.EDITOR.close()
