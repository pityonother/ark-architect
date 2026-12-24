"""Two-hammer experiment. Only the intended substitutions are allowed.

Everything here is a file/order recipe. The unmodified completion UI must
supply the extra candidates. The checks never infer menu availability.
"""

from copy import deepcopy

if __package__:
    from . import rose_research as study, rose_sequence as rose
else:
    import rose_research as study
    import rose_sequence as rose


RESERVED = frozenset({1517, 1519, 1632, 1634})
SEAMS = frozenset({1563, 1564, 1565, 1566, 1678, 1679, 1680, 1681})
LABELS = {
    "Floor_Stone_C": "Wooden/Floor_Wood_SM_New",
    "Pillar_Stone_C": "Wooden/Pillar_Wood_SM_New",
    "Pillar_Flat_Stone_C": "Tileset/Pillars/Flat/Pillar_Flat_Wood",
}


def reserve(entry):
    """Defer class selection to the player's independent menu candidates."""
    identity = (entry["skin"], entry["skinId"], entry["skinVariant"])
    if not (
        identity[0].startswith("/DollhouseDeluxe/")
        and identity[1] == 1375642
        and identity[2] in (48115, 48117, 48121)
        and entry["skinData"]["stringParams"]
    ):
        raise ValueError("只允许保留已知的非空变体")
    entry.update(skin="None", skinId=0, skinVariant=0)


def use_wood_marker(entry):
    """Wood is an input tier marker. Never request wood in the second supply."""
    code = entry["structure"].split(".")[-1]
    if code in LABELS:
        alt = LABELS[code]
        entry["structure"] = (
            "/Game/PrimalEarth/Structures/" + alt + "." + alt.split("/")[-1] + "_C"
        )
        return True
    return False


def tiers(source, name):
    rows = study.original(source)
    frame = study.frame_pair(source, name)
    shell, roof = frame["waves"]
    early = {
        i
        for i, e in rows.items()
        if e["skinVariant"] in (48115, 48117, 48119) and i not in RESERVED
    }
    if len(early) != 1898:
        raise ValueError("第一段数量变化")
    frame.update(
        labSpeed="quick",
        anchors=[0, 6],
        tiers=[[2, 0], [2, 2]],
        targets=[],
        look=[-4.5, 0],
    )
    furniture = {k: v for k, v in shell[1][1].items() if k != "StoneWall"}
    furniture["DecorBox"] = 9
    frame["waves"] = [
        [
            [
                False,
                dict(
                    shell[0][1],
                    WoodRailing=157,
                    StoneDoor=19,
                    StonePillar=290,
                    StoneWall=488,
                ),
            ],
            [False, dict(StoneFloor=54, StonePillar=42, DecorBox=284)],
        ],
        [[False, roof[0][1]], [False, dict(furniture, StonePillar=4)]],
    ]
    markers = 0
    for stage, (anchor, group, anchor_step) in enumerate(
        [(0, early, 0), (603, set(rows) - early, 6)]
    ):
        delta = rose.STEPS[anchor_step][2]
        ids = [anchor] + sorted(group - {anchor})
        if len(ids) != sum(sum(w.values()) for _, w in frame["waves"][stage]):
            raise ValueError("备料件数变化")
        target = [rose.translated(rows[i], delta) for i in ids]
        frame["targets"].append(target)
        data = deepcopy(target)
        for e in data:
            if (stage == 0 and e["skinVariant"] in (48115, 48117)) or (
                stage == 1 and e["skinVariant"] == 48121
            ):
                reserve(e)
            elif e["skinVariant"] == 48119:
                markers += int(use_wood_marker(e))
        p = frame["parts"][stage]
        p["ids"] = ids
        p["template"].update(
            name=f"0{stage + 1} 绯蔷宫 · 分批选肤实验",
            description=[
                "先仅模板等级建1518件，再模板等级优先补380件。只备石制地基和柱。完工先选模板皮肤、外墙、基础。需独立系列菜单。",
                "玻璃墙吸附，先建201件屋顶，再补四根半柱和45件灯具家具。完工先选模板皮肤、家具灯具。需独立系列菜单。",
            ][stage],
            entries=data,
        )
    deltas = [rose.STEPS[i][2] for i in frame["anchors"]]
    actual = study.entries(frame["parts"], deltas)
    goals = deepcopy(frame["parts"])
    for p, t in zip(goals, frame["targets"], strict=True):
        p["template"]["entries"] = t
    if (
        markers != 96
        or study.entries(goals, deltas) != rows
        or set(actual) != set(rows)
        or any(v["skinData"] != rows[i]["skinData"] for i, v in actual.items())
    ):
        raise ValueError("本次拆分未完整保留原稿和 VRT")
    return frame


def miniature(source, name):
    """Mirror the reservation and the material toggle with eighteen pieces."""
    model = study.menu_probe(source)
    garden = deepcopy(study.original(source)[2066])
    garden["loc"] = dict(x=150, y=600, z=0)
    goal = model["entries"] + [garden]
    model["entries"] = deepcopy(goal)
    for e in model["entries"][:-1]:
        reserve(e)
    if not use_wood_marker(model["entries"][-1]):
        raise ValueError("试件标记必须是地基")
    model.update(
        name="绯蔷宫 · 十八件完工选肤试件",
        description="前17件只用模板等级，再补1石地基切到模板等级优先。全程关施工套皮肤。完工选模板皮肤、外墙、基础、家具。独立试件，不计入正殿。",
    )
    return dict(
        id=name,
        parts=[dict(ids=list(range(18)), template=model)],
        how=["menu"],
        ledge=False,
        snapTest=False,
        labSpeed="quick",
        targets=[goal],
        anchors=[0],
        tiers=[[2, 0]],
        waves=[
            [
                [False, dict(StoneFloor=6, StoneWall=6, StoneCeiling=3, DecorBox=2)],
                [False, dict(StoneFloor=1)],
            ]
        ],
    )
