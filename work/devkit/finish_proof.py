"""Create versioned, read-only replay input. No player/entitlement data is edited.

The requested (wire) identity, intended identity and measured identity are
deliberately independent. Use the actual actor class for the applicability
matrix even on a material-substituted entry.
"""

from copy import deepcopy
import json
from pathlib import Path
import sqlite3

if __package__:
    from . import rose_research as research
else:
    import rose_research as research

read = research.read
BIND = "T"
FRONTIER = "/Game/Packs/Frontier/Structures/Frontier/Skins/StructureSkin_Tileset_Frontier.StructureSkin_Tileset_Frontier_C"
STEAM = "/Game/Packs/Steampunk/Structures/Tileset/StructureSkin_Tileset_Steampunk.StructureSkin_Tileset_Steampunk_C"
FLOOR = "/Game/PrimalEarth/Structures/Stone/Stone_Floor/Floor_Stone.Floor_Stone_C"
OFFICIAL = {"Frontier": (FRONTIER, 0, 0), "Steam": (STEAM, 0, 0)}
CLICKS = {
    "Template Skins": BIND,
    "Frontier Wood Structures": "Frontier",
    "Steampunk Structures": "Steam",
}


def canonical(data):
    if set(data) != {"stringParams", "floatParams", "objectParams", "nameParams"}:
        raise ValueError("参数字段不完整")
    return json.dumps(
        data, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )


def intent(e):
    return e["skin"], e["skinId"], e["skinVariant"], canonical(e["skinData"])


def seen(a):
    return (
        a.get("skin") or "None",
        a["cosmeticId"],
        a["cosmeticVariant"],
        canonical(
            dict(
                stringParams=a["skinStrings"],
                floatParams=a["skinFloats"],
                nameParams=a["skinNames"],
                objectParams=a["skinObjects"],
            )
        ),
    )


SCHEMA = """
create table experiment(run text primary key, total int, stages int, default_collision int, confirmed int);
create table family(run text,label text,path text,mod integer,series integer,primary key(run,label));
create table selected(run text,stage int,position int,label text,primary key(run,stage,position));
create table allowed(run text,structure text,label text,valid int,primary key(run,structure,label));
create table evidence(run text,stage int,built int,id int,press int,structure text,
    wire_skin text,wire_mod integer,wire_series integer,wire_data text,
    target_skin text,target_mod integer,target_series integer,target_data text,
    before_skin text,before_mod integer,before_series integer,before_data text,
    after_skin text,after_mod integer,after_series integer,after_data text,
    file_idx int,upload_idx int,wire_structure text,actor text,primary key(run,id),unique(run,stage,built));
"""


def placement_stream(folder, stage, part):
    records = {}
    by_id = stage["builtOrder"]
    for event in (folder / "placement-events.jsonl").read_text("utf8").splitlines():
        sample = json.loads(event)
        if sample["stage"] != stage["number"]:
            continue
        flags = sample["settings"]
        if flags["skin"] or not flags["paint"] or not flags["auto"]:
            raise ValueError("施工期间未全程使用原版自动建造与染色，或已打开施工套皮肤")
        for hit in sample["entries"]:
            i, upload, file = hit["id"], hit["upload"], hit["file"]
            if (
                not hit["actor"]
                or hit["built"] != len(records)
                or i in records
                or by_id[len(records)] != i
                or stage["order"][upload] != file
                or part["ids"][file] != i
            ):
                raise ValueError("放置顺序记录存在断点或编号不符")
            records[i] = dict(hit, press=sample["press"])
    if set(records) != set(part["ids"]):
        raise ValueError("缺失实体")
    return records


def insert(db, run, folder, targets, families, eligible):
    folder = Path(folder)
    job, scene = read(folder / "job.json"), read(folder / "scene.json")
    if (
        scene["state"] != "complete"
        or scene["diagnostic"]
        or not scene["defaultCollision"]
        or job["id"] != scene["job"]
        or job["how"] != ["menu"] * len(job["parts"])
        or scene["total"] != len(targets)
        or not 0 < len(scene["stages"]) <= 2
    ):
        raise ValueError("缺少完整的原版默认碰撞完工记录")
    db.execute(
        "insert into experiment values (?,?,?,?,?)",
        (run, len(targets), len(job["parts"]), 1, 1),
    )
    for label, identity in families.items():
        db.execute("insert into family values (?,?,?,?,?)", (run, label, *identity))
    for structure in sorted({e["structure"] for e in targets.values()}):
        for label in families:
            db.execute(
                "insert into allowed values (?,?,?,?)",
                (run, structure, label, int(eligible(structure, label))),
            )
    total = set()
    for n, (stage, part) in enumerate(
        zip(scene["stages"], job["parts"], strict=True), 1
    ):
        stage["number"] = n
        c = stage["comparison"]
        if (
            not stage["nativeRoundtrip"]
            or stage["changedOnUpload"]
            or stage["invalidSkins"]
            or not stage["accepted"]
            or not stage["selected"]
            or not stage["autoObserved"]
            or n > 1
            and not stage["snapped"]
            or stage["issues"]
            or c["missing"]
            or c["unexpected"]
            or c["paintDifferences"]
            or c["variantDifferences"]
            or c["flipDifferences"]
            or c["maxPosition"] > 0.1
            or c["maxDegrees"] > 0.1
        ):
            raise ValueError("构件、位置、染色、开关或菜单不一致")
        if job.get("waves"):
            research.check_stock(job, stage, n - 1)
        # FinishSequence clicks only Template Skins. Multiple choices require
        # the UI recording and actual final selection in the same order.
        picked = stage.get("clicked", ["Template Skins"])
        if (
            not picked
            or stage.get("actual", picked) != picked
            or len(set(picked)) != len(picked)
        ):
            raise ValueError("实选项目与按键顺序不符")
        for pos, title in enumerate(picked):
            db.execute(
                "insert into selected values (?,?,?,?)", (run, n, pos, CLICKS[title])
            )
        placements = placement_stream(folder, stage, part)
        ordered = read(folder / f"ordered-{n:02d}.json")["entries"]
        pairs = {i: k for i, k, *_ in c["pairs"]}

        def actors(suffix):
            data = read(folder / f"actors-{n:02d}{suffix}.json")
            m = {x["name"]: x for x in data}
            if len(m) != len(data) or set(m) != set(pairs.values()):
                raise ValueError("现场实体缺失或重名")
            return m

        before, after = actors(""), actors("-after")
        for i, point in placements.items():
            actor = pairs[i]
            file, upload = point["file"], point["upload"]
            a, b = before[actor], after[actor]
            target = targets[i]
            wire = part["template"]["entries"][file]
            if (
                i in total
                or point["actor"]["name"] != actor
                or a["cl"] != target["structure"]
                or b["cl"] != a["cl"]
                or point["actor"]["cl"] != a["cl"]
                or intent(wire) != intent(ordered[upload])
            ):
                raise ValueError(f"原文件、上传顺序或现场原件不一致 #{i}")
            data = (
                run,
                n,
                point["built"],
                i,
                point["press"],
                a["cl"],
                *intent(wire),
                *intent(target),
                *seen(a),
                *seen(b),
                file,
                upload,
                wire["structure"],
                actor,
            )
            db.execute(
                "insert into evidence values (" + ",".join("?" * len(data)) + ")", data
            )
            total.add(i)
    if total != set(targets):
        raise ValueError("核对编号缺失")


def official(db, folder):
    # The intended fallback on a classless floor is explicitly Frontier.
    p = read(folder / "job.json")["parts"][0]
    targets = dict(zip(p["ids"], deepcopy(p["template"]["entries"]), strict=True))
    for e in targets.values():
        if e["structure"] != FLOOR:
            raise ValueError("仅适用于官方地基对照")
        if e["skin"] == "None":
            e["skin"] = FRONTIER
    insert(db, folder.name, folder, targets, OFFICIAL, lambda cl, k: cl == FLOOR)


def dream(db, run, folder, targets, matrix):
    families = {
        str(e["skinVariant"]): intent(e)[:3]
        for e in targets.values()
        if e["skin"] != "None"
    }
    if any(
        k != "0" and k not in ("48115", "48117", "48119", "48121") for k in families
    ):
        raise ValueError("未知 Dreamhouse 系列")

    def compatible(cl, series):
        flag = matrix[cl.split(".")[-1]][series]
        if flag["event"] != flag["table"]:
            raise ValueError("适用事件与模型表不一致")
        return flag["event"]

    insert(db, run, folder, targets, families, compatible)


def mixed(db, folder, matrix):
    """Authorized mixed menu control, force the late class from the file only."""
    spec = read(folder / "job.json")
    p = spec["parts"][0]
    targets = dict(zip(p["ids"], deepcopy(p["template"]["entries"]), strict=True))
    garden = next(e for e in targets.values() if e["skinVariant"] == 48119)
    if not matrix["Floor_Stone_C"]["48119"]["event"]:
        raise ValueError("花园不适用")
    for e in targets.values():
        if e["structure"] != FLOOR:
            raise ValueError("仅适用于跨批次地基对照")
        if e["skin"] == "None":
            e["skin"] = FRONTIER
    insert(
        db,
        folder.name,
        folder,
        targets,
        {"Frontier": OFFICIAL["Frontier"], "48119": intent(garden)[:3]},
        lambda cl, k: cl == FLOOR,
    )


def verify_events(folder, matrix):
    """Check every unskinned actor independently. Reject a context-sensitive class."""
    scene = read(folder / "scene.json")
    seen = set()
    for n, stage in enumerate(scene["stages"], 1):
        data = read(folder / f"valid-{n:02d}.json")
        names = {str(i): actor for i, actor, *_ in stage["comparison"]["pairs"]}
        if set(names) != set(data) or seen.intersection(names):
            raise ValueError("事件检测缺失或重复")
        seen.update(names)
        if (
            stage["available"].count("Template Skins") != 1
            or stage["missingSkinRights"]
            or stage.get("clicked")
            or not stage["accepted"]
        ):
            raise ValueError("未观察到原版模板候选")
        for i, actor in data.items():
            cl = actor["structure"].split(".")[-1]
            evidence = {s: t["event"] for s, t in matrix[cl].items()}
            if (
                len(evidence) != 4
                or names[i] != actor["actor"]
                or actor["eligible"] != evidence
            ):
                raise ValueError(f"当前实体与原始适用矩阵不一致 #{i}")
    return len(seen) * 4


def verify_palace(source, folder, matrix):
    if __package__:
        from . import finish_plan as plan
    else:
        import finish_plan as plan
    job = read(folder / "job.json")
    if plan.tiers(source, job["id"]) != job:
        raise ValueError("分批实验方案和现场输入不符")
    scene = read(folder / "scene.json")
    stage1, stage2 = scene["stages"]
    expected = research.original(source)
    if (
        stage2["snapParent"].split(".")[-1]
        != dict((i, a) for i, a, *_ in stage1["comparison"]["pairs"])[378]
        or stage2["anchor"] != 603
        or not stage2["snapped"]
    ):
        raise ValueError("第二锤未吸附到预定的墙")
    for n, stage in enumerate(scene["stages"]):
        target = job["targets"][n]
        order = stage["builtOrder"]
        if stage["displacement"] > 0.08 or any(
            abs(d) > 0.01 for d in stage["rotation"]
        ):
            raise ValueError("落点或朝向改变")
        seen = []
        for b, stock in enumerate(stage["stock"]):
            if any(
                p["materialMode"] != job["tiers"][n][b]
                for p in stage["pressesAt"]
                if stock["at"] <= p["at"] < stock["at"] + len(stock["builtIds"])
            ):
                raise ValueError("材料档位与计划不符")
            seen.extend(stock["builtIds"])
        if seen != order or len(set(order)) != len(target):
            raise ValueError("补料与实际顺序不符")
        boundary = 1518 if n == 0 else 201
        prefix = {48115, 48117} if n == 0 else {0}
        if {expected[i]["skinVariant"] for i in order[:boundary]} != prefix or any(
            expected[i]["skinVariant"] in prefix for i in order[boundary:]
        ):
            raise ValueError("系列跨过分界")
        # visited is cumulative, ids is the delta since the previous observation.
        cursor = 0
        for sample in stage["skinChecks"]:
            stop = sample["visited"]
            if (
                not cursor < stop <= len(order)
                or sample["series"] != [[48119], [48115]][n]
                or sample["ids"] != order[cursor:stop]
            ):
                raise ValueError("原生扫描顺序或系列和回放不符")
            cursor = stop
        if cursor != len(order):
            raise ValueError("未观察到完工扫描结束")
        if stage["timing"]["restoredClock"] != stage["timing"]["priorClock"]:
            raise ValueError("实验时钟未恢复")
    if not plan.SEAMS.issubset(
        stage1["stock"][1]["builtIds"]
    ) or not plan.RESERVED.issubset(stage2["stock"][1]["builtIds"]):
        raise ValueError("关键支撑件次序变化")
    checks = verify_events(folder, matrix)
    saved = read(folder / "readback-native.json")
    if (
        len(saved["items"]) != 2148
        or saved["same"] != 2148
        or not all(row["same"] for row in saved["items"].values())
    ):
        raise ValueError("保存取样不符")
    return dict(
        checks=checks,
        total=scene["total"],
        seconds=round(scene["stop"] - scene["start"], 2),
        positions=[s["comparison"]["maxPosition"] for s in scene["stages"]],
        views=stage1.get("viewChecks", []),
        yaws=[s["comparison"]["maxDegrees"] for s in scene["stages"]],
    )


def build(path, source, root, matrix, palace="rose-tier03", small="rose-mini02"):
    if __package__:
        from . import finish_plan as plan
    else:
        import finish_plan as plan
    if path.exists():
        raise FileExistsError(path)
    evidence = verify_palace(source, root / palace, matrix)
    job = read(root / small / "job.json")
    expected = plan.miniature(source, job["id"])
    if job.get("dreamhouse") is True:
        expected["dreamhouse"] = True
    if job != expected or verify_events(root / small, matrix) != 72:
        raise ValueError("试件与方案不一致")
    db = sqlite3.connect(path)
    try:
        db.executescript(SCHEMA)
        with db:
            for name in ("prefix-06", "prefix-11", "gap-0369"):
                official(db, root / name)
            mixed(db, root / "prefix-rose", matrix)
            probe = root / "cancel-03"
            p = read(probe / "job.json")["parts"][0]
            dream(
                db,
                "cancel",
                probe,
                dict(zip(p["ids"], p["template"]["entries"], strict=True)),
                matrix,
            )
            dream(db, "mini", root / small, dict(enumerate(job["targets"][0])), matrix)
            dream(db, "palace", root / palace, research.original(source), matrix)
        if db.execute("pragma integrity_check").fetchall() != [("ok",)]:
            raise ValueError("核查库校验失败")
    finally:
        db.close()
    return evidence
