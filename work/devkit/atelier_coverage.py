"""Compare a verified Atelier run to the signed Rose Palace design, entirely offline.

python -B work/devkit/atelier_coverage.py <run folder> <report.md>
"""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re

if __package__:
    from . import rose_study as rose
    from .atelier_plan import BY_CLASS
    from .atelier_verify import same_value
else:
    import rose_study as rose
    from atelier_plan import BY_CLASS
    from atelier_verify import same_value

WORK = Path(__file__).resolve().parents[1]
MOD, VERSION = 1375642, "9404233"
FAMILIES = {48115: "基础建筑", 48117: "外墙", 48119: "花园", 48121: "家具灯具"}
BOX = "/Game/PrimalEarth/Structures/DecorBox/StructureBP_DecorBox_Small.StructureBP_DecorBox_Small_C"


def palace():
    """Only count source entries checked against the original provider and version."""
    original = rose.study.original(rose.pristine(rose.DEFAULT_PAIR))
    tags = rose.load(WORK / "snap/catalog.json")["classes"]
    registrations = rose.load(WORK / "output/skins/index/registrations.json")
    families = {
        r["cid"]: r
        for r in registrations
        if r["id"] == MOD and str(r["version"]) == VERSION
    }
    counts, variants = Counter(), {}
    for row in original.values():
        if row["skin"] == "None":
            continue
        tag = (
            "DecorBox_Small"
            if row["structure"] == BOX
            else tags[row["structure"]]["tag"]
        )
        mod, cid = row["skinId"], row["skinVariant"]
        family = families[cid]
        (vrt,) = row["skinData"]["stringParams"]
        if (
            mod != MOD
            or cid not in FAMILIES
            or family["skin"] != row["skin"]
            or not re.fullmatch(r"VRT\^[1-9][0-9]*", vrt)
        ):
            raise ValueError("原稿系列、皮肤类或变体与本机登记不符")
        n = int(vrt[4:])
        key = mod, cid, tag, n
        if key not in variants:
            (group,) = [g for g in family["props"]["SkinData"] if g["Tag"] == tag]
            variants[key] = group["Variants"][n - 1]
        counts[key] += 1
    if (len(counts), counts.total()) != (52, 1947):
        raise ValueError("绯蔷宫原稿统计与基准不符")
    return counts, variants


def matches(checked, variants):
    """Use the historical run's source mapping, not a regenerated experiment spec."""
    summary, rows = checked["summary"], checked["rows"]
    if (
        summary["passed"] is not True
        or summary["saveMatches"] != len(rows)
        or summary["total"] != len(rows)
        or not rows
        or sorted(r["id"] for r in rows) != list(range(len(rows)))
        or summary["unique"] != len({(r["tag"], r["number"]) for r in rows})
    ):
        raise ValueError("需要通过核对且完整回存的实测记录")
    result, names = defaultdict(list), {}
    for row in rows:
        slot = row["tag"], row["number"]
        if (
            row["parameters"] is not True
            or row["geometry"] is not True
            or row["issues"]
            or not row["meshes"]
            or Counter(row["meshes"]) != Counter(row["expected"])
            or names.setdefault(slot, row["name"]) != row["name"]
        ):
            raise ValueError(f"实测第 {row['id']} 件的校验记录不完整或互相矛盾")
        m = re.fullmatch(r"Source (\d+) / (\d+)", row["name"])
        if not m or not all(p.startswith("/DollhouseDeluxe/") for p in row["meshes"]):
            continue
        key = MOD, int(m[1]), row["tag"], int(m[2])
        if key not in variants:
            continue
        expected = Counter(
            c["StaticMesh"]["AssetPathName"] for c in variants[key]["Components"]
        )
        if Counter(row["meshes"]) != expected:
            raise ValueError(f"实测第 {row['id']} 件的模型与来源变体不符")
        result[key].append((row["number"], row["id"]))
    return result


def actor_comparison(folder, hits, archive):
    """Compare actual geometry from both PIE sessions, independent of the recipe."""
    samples = {r["id"]: r["actor"] for r in rose.load(folder / "appearances.json")}
    baseline = defaultdict(list)
    for path in sorted(archive.rglob("actors-*-after.json")):
        for actor in rose.load(path):
            if actor.get("cosmeticId") != MOD or not actor.get("visible"):
                continue
            names = actor.get("skinStrings", [])
            if len(names) != 1 or not re.fullmatch(r"VRT\^[1-9][0-9]*", names[0]):
                continue
            k = (
                MOD,
                actor["cosmeticVariant"],
                BY_CLASS.get(actor["cl"]),
                int(names[0][4:]),
            )
            if k in hits and all(c.get("local") for c in actor["visible"]):
                baseline[k].append((path, actor))

    def geometry(components):
        return sorted((c["asset"], c["local"]) for c in components)

    def material_names(components):
        def normalize(path):
            return re.sub(r"^MID_(.+)_\d+$", r"\1", path.rsplit(".", 1)[-1])

        return sorted(
            (c["asset"], [normalize(m) for m in c["materials"]]) for c in components
        )

    result = [
        "",
        "## 同款原皮肤的实建对照",
        "",
        "按底层类、来源包、系列和原 VRT 查找以往的 PIE 记录。每款比较所有可用记录与本轮样本。"
        "几何核对模型路径、局部坐标、旋转和缩放。材质只按槽比较去掉动态实例编号后的名称。"
        "表中列出一个示例，其他记录可能含同一建筑的重复读数。",
        "",
        "| 系列 / 原 VRT | 底层标签 | 样本数 | 几何 | 材质名 | 以往记录示例 |",
        "|---|---|---:|---|---|---|",
    ]
    for k, matches_for_key in sorted(hits.items()):
        references = baseline[k]
        targets = [samples[i] for _, i in matches_for_key]
        pairs = [(o["visible"], n["visible"]) for _, o in references for n in targets]
        geo = all(same_value(geometry(a), geometry(b)) for a, b in pairs)
        material = all(material_names(a) == material_names(b) for a, b in pairs)
        sample = "未采集"
        if references:
            path, actor = references[-1]
            sample = f"{path.relative_to(archive).as_posix()} · {actor['name']}"

        def label(ok):
            return ("一致" if ok else "有差异") if pairs else "待查"

        result.append(
            f"| {k[1]} / {k[3]} | {k[2]} | {len(targets)} | {label(geo)} | {label(material)} | {sample} |"
        )
    return result


def report(folder, archive=None):
    counts, variants = palace()
    checked = rose.load(folder / "checked.json")
    hits = matches(checked, variants)
    summary = checked["summary"]
    same = sum(counts[k] for k in hits)
    n = sum(map(len, hits.values()))
    lines = [
        "# 绯蔷宫 · 统一主题小样覆盖情况",
        "",
        f"小样实建 {summary['total']} 件，使用 {summary['unique']} 款变体。其中 {n} 件命中绯蔷宫的 "
        f"**{len(hits)} / {len(counts)} 组**外观。原稿使用这些外观共 {same:,} 次，"
        f"其余 {len(counts) - len(hits)} 组涉及 {counts.total() - same:,} 件。",
        "",
        f"**{same:,} 是原稿同款构件数量。** 这次只验证小样，未逐件验证整宫的摆放姿态、"
        "染色、材质参数、灯光或自动施工。原稿有 201 件保留原建筑外观，未计入 1,947 件带皮肤构件。",
        "",
        "## 按原系列统计",
        "",
        "| 原系列 | 命中组数 / 原稿组数 | 命中同款件数 / 原稿件数 | 待测组数 |",
        "|---|---:|---:|---:|",
    ]
    for cid, name in FAMILIES.items():
        keys = {k for k in counts if k[1] == cid}
        used = keys & hits.keys()
        lines.append(
            f"| {name} {cid} | {len(used)} / {len(keys)} | "
            f"{sum(counts[k] for k in used):,} / {sum(counts[k] for k in keys):,} | {len(keys - used)} |"
        )
    lines += [
        "",
        "## 逐组清单",
        "",
        f"来源为 Deluxe Dreamhouse（{MOD}，版本 {VERSION}）。按来源包、系列、底层标签和原 VRT 区分。"
        "仅计入参数、模型和回存通过，且可见网格与来源注册表相符的完整款式。"
        "自制对照、其他包和只引用材质的试块均不计入。",
        "",
        "统一 VRT 对应工坊小样的编号。实测编号从 0 开始，可在运行目录的 `checked.json` 中查找。",
        "",
        "| 原系列 | 底层标签 | 原 VRT | 外观名 | 原稿件数 | 统一 VRT | 实测编号 |",
        "|---:|---|---:|---|---:|---|---|",
    ]
    for k in sorted(counts):
        _, cid, tag, vrt = k
        name = " ".join(variants[k]["Name"].split()).replace("|", "｜")
        observed = hits.get(k, [])
        numbers = "、".join(map(str, sorted({n for n, _ in observed}))) or "待测"
        ids = "、".join(map(str, sorted(i for _, i in observed))) or "—"
        lines.append(
            f"| {cid} | {tag} | {vrt} | {name} | {counts[k]} | {numbers} | {ids} |"
        )
    if archive is not None:
        lines += actor_comparison(folder, hits, archive)
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--archive", type=Path, help="原皮肤 PIE 实建记录目录")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".md":
        parser.error("请指定 .md 输出文件")
    text = report(args.run, args.archive)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(text, encoding="utf-8")
    print(text.splitlines()[2])
