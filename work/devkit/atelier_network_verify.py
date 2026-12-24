"""Offline audit and portable evidence bundle for the three rose1 listen2 trials."""

import argparse
import hashlib
import json
import math
from pathlib import Path

CASES = {
    "net-front": "Frontier 官皮",
    "net-atelier": "工坊统一主题",
    "net-dream": "Dreamhouse 原类",
}
FILES = """job.json scene.json 01.template ordered-01.json placement-events.jsonl
actors-01.json actors-01-after.json final-01.json observer.json native-return.json native-return.template""".split()
LATE = {
    "beforeMove": "later-client-1798123502.json",
    "lateServer": "later-server-1798123555.json",
    "lateClient": "later-client-1798123555.json",
}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def indexed(rows):
    actors = {a["structureId"]: a for a in rows}
    check(len(actors) == len(rows) and all(actors), "快照含空值或重复 structureId")
    return actors


def xyz(entry):
    return tuple(entry["loc"][k] for k in "xyz")


def relative_keys(entries):
    # Native saves choose a different local origin and can reorder the entries.
    origin = tuple(map(min, zip(*map(xyz, entries))))
    keys = [
        (e["structure"], tuple(x - o for x, o in zip(xyz(e), origin))) for e in entries
    ]
    check(len(keys) == len(set(keys)) == 12, "相对坐标无法唯一识别建筑")
    return keys


def appearance(row):
    if "structureId" in row:
        data = {
            k + "Params": row["skin" + k.title() + "s"]
            for k in ("string", "float", "name", "object")
        }
        return [row["skin"], row["cosmeticId"], row["cosmeticVariant"], data]
    return [row["skin"], row["skinId"], row["skinVariant"], row["skinData"]]


def compare(row, expected, host):
    actual = appearance(row)
    checks = {
        k: a == b
        for k, a, b in zip(
            ("skin", "cosmeticId", "cosmeticVariant", "params"), actual, expected
        )
    }
    checks["complete"] = all(checks.values())
    checks["equalsHost"] = actual == appearance(host)
    if "structureId" in row:
        checks["meshEqualsHost"] = sorted(row["visibleMeshes"]) == sorted(
            host["visibleMeshes"]
        )
    return {
        "actual": actual,
        "visibleMeshes": row.get("visibleMeshes"),
        "checks": checks,
    }


def audit(folder, late, solo=False):
    scene = read(folder / "scene.json")
    (stage,) = scene["stages"]
    source = read(folder / "job.json")["parts"][0]["template"]["entries"]
    uploaded = read(folder / "ordered-01.json")["entries"]
    saved = read(folder / "native-return.json")["entries"]
    lookup = dict(zip(relative_keys(saved), range(len(saved))))
    keys = relative_keys(source)
    events = [
        e
        for line in (folder / "placement-events.jsonl")
        .read_text(encoding="utf-8-sig")
        .splitlines()
        for e in json.loads(line)["entries"]
    ]
    order = [e["id"] for e in events]
    check(
        scene["network"] == ("standalone" if solo else "listen2")
        and scene["state"] == "complete"
        and stage["nativeRoundtrip"]
        and stage["invalidSkins"] == 0
        and scene["defaultCollision"]
        and stage["autoObserved"]
        and not stage["flags"]["apply"]
        and stage["timing"]["preset"] == "stock"
        and stage["templateClicks"] == stage["acceptClicks"] == 1
        and stage["accepted"],
        "对照条件不符",
    )
    check(
        order == stage["builtOrder"] == stage["order"]
        and sorted(order) == list(range(12))
        and uploaded == [source[i] for i in order]
        and set(keys) == set(lookup),
        "上传、建造或回存范围不符",
    )
    frames = {
        key: indexed(read(folder / (file + ".json")))
        for key, file in (
            ("before", "actors-01"),
            ("after", "actors-01-after"),
            ("host", "final-01"),
        )
    }
    if not solo:
        frames["observer"] = indexed(read(folder / "observer.json"))
    frames.update(late)
    rows = []
    for n, event in enumerate(events):
        i, sid = event["id"], event["actor"]["structureId"]
        host = frames["host"][sid]
        world = [a + b for a, b in zip(stage["origin"], xyz(source[i]))]
        expected = appearance(source[i])
        j = lookup[keys[i]]
        check(saved[j]["rot"] == source[i]["rot"], "回存朝向不符")
        result = {"saved": compare(saved[j], expected, host)}
        for key, actors in frames.items():
            actor = actors[sid]
            check(
                actor["cl"] == source[i]["structure"]
                and math.dist(world, actor["location"]) < 0.2,
                f"{sid} 在 {key} 的建筑类型或位置不符",
            )
            result[key] = compare(actor, expected, host)
        rows.append(
            dict(
                structureId=sid,
                fileIndex=i,
                buildIndex=n,
                savedIndex=j,
                expected=expected,
                stages=result,
            )
        )
    totals = {
        k: {f: sum(r["stages"][k]["checks"][f] for r in rows) for f in v["checks"]}
        for k, v in rows[0]["stages"].items()
    }
    return dict(
        totals=totals,
        rows=rows,
        order=order,
        skinBatches=stage.get("skinChecks", []),
        previewReopens=stage.get("reopens", 0),
        secondsToFinalCapture=round(1798123555 - scene["stop"])
        if "lateClient" in late
        else None,
    )


def report(results):
    lines = [
        "# 模板锤双人联机对照",
        "",
        "DevKit 5.8.3 本机 Listen 双人 PIE。房主按原速、默认碰撞自动建造三组各 12 块石地基。"
        "施工时关闭套肤，完工后每组选择一次 Template Skins 并确认一次。三组共 36 件，上传排序后外观字段仍与输入一致。",
        "",
        "## 工坊游戏数据，只挂载外部资源",
        "",
        "下表按目标皮肤类、模组号、系列和四组参数全部一致计数。末列独立比较可见模型路径，主机和观察端一起显示石地基也算模型相同。",
        "",
        "| 目标 | 主机 | 主机回存 | 观察端首检 | 观察端返回 | 返回时模型与主机相同 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for case, label in CASES.items():
        test = results[case]
        t = test["totals"]
        counts = [t[k]["complete"] for k in ("host", "saved", "observer", "lateClient")]
        lines.append(
            f"| {label} | "
            + " | ".join(
                f"{n}/12" for n in counts + [t["lateClient"]["meshEqualsHost"]]
            )
            + " |"
        )
        # The narrative below is specific to this capture. Never publish it for different observations.
        ok = case != "net-dream"
        check(
            counts == ([12, 12, 0, 12] if ok else [0] * 4)
            and t["observer"]["params"] == 0
            and all(
                t[k]["equalsHost"] == 12
                for k in ("after", "saved", "lateClient", "lateServer")
            )
            and all(t[k]["meshEqualsHost"] == 12 for k in ("lateServer", "lateClient")),
            "结果已变，请重审说明",
        )
        for r in test["rows"]:
            obs = r["stages"]["observer"]
            last = ok and r["buildIndex"] >= 10
            mesh = (
                {"net-front": "SM_Frontier_FloorSquare", "net-atelier": "Cube"}.get(
                    case
                )
                if last
                else "SM_Stone_Floor"
            )
            check(
                obs == r["stages"]["beforeMove"]
                and obs["checks"]["skin"] == last
                and not obs["actual"][3]["stringParams"]
                and [m.split(".")[-1] for m in obs["visibleMeshes"]] == [mesh]
                and (ok or r["stages"]["host"]["actual"][0] == "None"),
                "观察结果变化，请重审说明",
            )
    lines += [
        "",
        "## 实际差异",
        "",
        "- Frontier 与统一主题在主机及回存中已完整。确认至少 12 秒后，观察端首检仍只有每组最后两件有目标皮肤类，两组都没有一件带 VRT。"
        "前十件均显示石地基，末两件分别显示 Frontier 地基和占位方块 Cube。房主两组均按 10 件、2 件分批应用。"
        "Frontier 放置前的预览重开过一次，模板皮肤仍只选了一次。",
        "- 在第三组结束、观察者走远前，前两组仍与首检相同。约 53 秒后的返回快照中，前两组的 24 件皮肤、参数及可见模型路径与主机一致。期间同时发生了等待和移动，无法区分哪一项触发刷新。"
        "没有据此测定同步所需秒数，也没有检验材质、光照或像素一致性。",
        "- Dreamhouse 原类 1375642 / 48115 资源已挂载可读，本轮未在当前游戏数据表（PGD）注册。"
        "主机和回存从一开始就未套上皮肤，观察端返回后仍是普通石地基。仅这组无法确定失败原因，不能推广为所有服务器禁用第三方外观。",
        "",
        "## 如何复查",
        "",
        "逐件记录见 [核对结果.json](核对结果.json)。每组的 placement-events.jsonl 关联原文件索引和 structureId，"
        "所有实体快照按 structureId 核对。原生回存没有实体 ID，按建筑类型与去掉整体平移后的唯一相对坐标对齐。"
        "三个索引均从 0 起。各组 observer.json 还可包含之前组的建筑。走远前和返回后的快照共用 net-dream 下的 `later-*.json`。"
        "本次只覆盖房主操作的本机双人联机，未验证独立专服。",
    ]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--solo", type=Path, help="同样三份原生文件在单机执行后的记录")
    parser.add_argument("--default-pgd", type=Path, help="默认游戏数据下的同一外观对照")
    parser.add_argument(
        "--warm", action="store_true", help="同时核对读取资源后重新启用工坊的两组"
    )
    parser.add_argument("--repeat", type=Path, help="预读后按原顺序再建三组")
    args = parser.parse_args()
    src, out = args.source.resolve(), args.out.resolve()
    check(src != out and src not in out.parents, "输出目录须独立于原始证据")
    late = {key: indexed(read(src / "net-dream" / f)) for key, f in LATE.items()}
    data = {case: audit(src / case, late) for case in CASES}
    check(
        len({r["structureId"] for d in data.values() for r in d["rows"]}) == 36,
        "三组建筑 ID 有重复",
    )
    text = report(data)
    sources = {k: src / k for k in CASES}
    if args.solo:
        solo = args.solo.resolve()
        check(solo != out and solo not in out.parents, "单机证据与输出目录需分开")
        text += "\n## 同一文件切换运行模式\n\n以下三组各自使用与联机完全相同的原生文件，已逐字节对照。原速、默认碰撞、同一套本机资源和游戏数据，均为完工后选择一次模板皮肤。\n\n"
        text += "| 目标 | 单机实体 | 单机回存 | 联机房主实体 | 联机房主回存 |\n|---|---:|---:|---:|---:|\n"
        for k, label in CASES.items():
            alt = k.replace("net-", "solo-")
            sources[alt] = solo / alt
            check(
                (sources[k] / "01.template").read_bytes()
                == (sources[alt] / "01.template").read_bytes(),
                "原生文件不同",
            )
            data[alt] = audit(sources[alt], {}, True)
            check(data[k]["order"] == data[alt]["order"], "建造顺序变化")
            counts = [
                data[name]["totals"][phase]["complete"]
                for name in (alt, k)
                for phase in ("host", "saved")
            ]
            text += f"| {label} | " + " | ".join(f"{n}/12" for n in counts) + " |\n"
    hashes = []
    if args.default_pgd:
        base = args.default_pgd.resolve()
        check(
            base != out and base not in out.parents, "默认数据对照目录与输出目录需分开"
        )
        text += "\n## 恢复默认游戏数据后的 Dreamhouse 原类\n\n移除本地主题的地图覆盖，重载 TestMapArea，读取 Dreamhouse 的 ModDataAsset 及四个原始皮肤类。该步骤会预加载相关资源。直接复用与前面相同的 1375642 / 48115 文件。\n\n"
        text += "| 原版游戏数据 | 自动建成 | 完工后皮肤及参数 | 回存文件 |\n|---|---:|---:|---:|\n"
        cases = [("base-solo", "单机"), ("base-net", "联机房主")]
        if args.warm:
            cases.extend([("warm-solo", "单机"), ("warm-net", "联机房主")])
        for k, label in cases:
            is_solo = k.endswith("-solo")
            sources[k] = base / k
            path = base / (k + "-pgd.json")
            info = read(path)
            if k.startswith("warm-"):
                check(
                    info["gd"].startswith("/ArchitectAtelier/")
                    and info["slots"] == [2],
                    "工坊游戏数据不符",
                )
                if is_solo:
                    text += "\n## 重新启用工坊，再读一次 Dreamhouse 的登记表和皮肤类\n\n| 工坊游戏数据 | 自动建成 | 完工后皮肤及参数 | 回存文件 |\n|---|---:|---:|---:|\n"
            else:
                check(
                    info["gd"].startswith("/Game/PrimalEarth/") and not info["slots"],
                    "未恢复默认游戏数据",
                )
            check(
                (sources[k] / "01.template").read_bytes()
                == (src / "net-dream" / "01.template").read_bytes(),
                "原生文件不一致",
            )
            extra = {f.stem: indexed(read(f)) for f in sources[k].glob("later-*.json")}
            record = audit(sources[k], extra, is_solo)
            check(record["order"] == data["net-dream"]["order"], "施工顺序不同")
            data[k] = dict(record, registration=info)
            totals = record["totals"]
            text += f"| {label} | 12/12 | {totals['host']['complete']}/12 | {totals['saved']['complete']}/12 |\n"
            meta = path.read_bytes()
            out.mkdir(exist_ok=True, parents=True)
            (out / path.name).write_bytes(meta)
            hashes.append(f"{hashlib.sha256(meta).hexdigest()}  {path.name}")
        text += "\n## 房主完工后，另一名玩家实际收到的外观\n\n"
        for case, label in (("base-net", "原版游戏数据"), ("warm-net", "工坊游戏数据")):
            if case not in data:
                continue
            t = data[case]["totals"]
            text += f"- {label}下，初次采样识别正确皮肤类 {t['observer']['skin']}/12，含参数完全符合 {t['observer']['complete']}/12。"
            for name in sorted(t):
                if name.startswith("later-client"):
                    elapsed = round(
                        int(name.rsplit("-", 1)[-1])
                        - read(sources[case] / "scene.json")["stop"]
                    )
                    text += (
                        f"首检后约 {elapsed} 秒，完整匹配 {t[name]['complete']}/12。"
                    )
            text += "\n"
        text += "\n这些是独立测试世界的快照，不能证明长期同步结果。专用服务器 PIE 在武器输入阶段退出，没有取得专服完工数据。\n"
    if args.repeat:
        parent = args.repeat.resolve()
        check(parent != out and parent not in out.parents, "联机复测与输出目录需分开")
        text += "\n## 再按原顺序建造\n\n开启全新的 Listen 双人 PIE 前预读 Dreamhouse 的 ModDataAsset 及四个皮肤类，保留工坊游戏数据。三个模板的文件字节、构件次序、同场先后顺序和角色站位分别与首轮对照。\n\n"
        samples = sorted((parent / "repeat-dream").glob("later-client-*.json"))
        snapshots = {f.stem: indexed(read(f)) for f in samples}
        text += "| 目标 | 主机首轮 | 主机复测 | 复测回存 | 复测旁观首检 | 旁观者离开前 | 返回后 |\n|---|---:|---:|---:|---:|---:|---:|\n"
        check(len(samples) == 2, "需要旁观者离开前及返回后的快照")
        for n, (k, label) in enumerate(CASES.items()):
            dst = k.replace("net-", "repeat-")
            d = sources[dst] = parent / dst
            check(
                (d / "01.template").read_bytes()
                == (src / k / "01.template").read_bytes(),
                "联机复测输入不同",
            )
            scene = read(d / "scene.json")
            check(
                scene["previousCount"] == n * 12
                and scene["offset"] == read(src / k / "scene.json")["offset"],
                "前序数量或站位不符",
            )
            item = data[dst] = audit(d, snapshots)
            check(item["order"] == data[k]["order"], "联机复测施工次序变化")
            stats = [data[k]["totals"]["host"]["complete"]] + [
                item["totals"][phase]["complete"]
                for phase in ("host", "saved", "observer", *snapshots)
            ]
            text += f"| {label} | " + " | ".join(f"{n}/12" for n in stats) + " |\n"
        dt = int(samples[-1].stem.split("-")[-1]) - int(samples[0].stem.split("-")[-1])
        text += f"\n离开前与返回后两次快照相隔约 {dt} 秒。未重新套用皮肤。移动和等待同时发生。同一编辑器进程会保留已载入的资源，复测无法证明某个具体文件或函数单独决定结果。\n"
    for case, path in sources.items():
        (out / case).mkdir(exist_ok=True, parents=True)
        files = FILES + (list(LATE.values()) if case == "net-dream" else [])
        if case in ("base-net", "warm-net", "repeat-dream"):
            files += sorted(q.name for q in path.glob("later-*.json"))
        for name in files:
            if name == "observer.json" and (
                case.startswith("solo-") or case.endswith("-solo")
            ):
                continue
            content = (path / name).read_bytes()
            (out / case / name).write_bytes(content)
            hashes.append(f"{hashlib.sha256(content).hexdigest()}  {case}/{name}")
    (out / "SHA256SUMS.txt").write_text("\n".join(hashes) + "\n", encoding="utf-8")
    (out / "核对结果.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (out / "联机对照.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
