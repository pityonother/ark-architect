"""Compare selected White Ray meshes against the actual Lingbo PIE capture.

Usage: python -B -X utf8 tools/tide_compare.py work/output/manta-pie/SESSION/TRIAL

Read tide.json and native/audit.json. Match only within each specified host,
without using construction order, workshop transforms or global nearest matches.
Optional shift is the translation from the original to the new relative position
in cm. Coverage reports excluded original pieces separately from the pass rate.
"""

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path

from fin_compare import LIMITS, REFERENCE, ROOT, basis, delta, pair, vec

ZONES = ROOT / "work/output/manta/zones.json"
ERRORS = ("positionCm", "angleDeg", "scaleError")
TESTS = ("positionOK", "angleOK", "scaleOK", "colorsOK", "geometryOK", "fullOK")


def index_actors(data, mode):
    meta = data["meta"]
    if meta["mode"] != mode or meta["yaw"] != 0:
        raise ValueError(f"Expected {mode} capture with yaw=0: {meta}")
    actors = {}
    for entry in data["entries"]:
        i = entry["index"]
        if type(i) is not int or i < 0 or i in actors:
            raise ValueError(f"Invalid or duplicate {mode} index {i}")
        actors[i] = entry["actual"]
    return actors, vec(meta["origin"])


def meshes(index, actor, origin, shift=(0, 0, 0)):
    if not actor or actor["hidden"] or not actor["visible"]:
        return []
    colors = tuple(actor["colors"])
    if len(colors) != 6:
        raise ValueError(f"Expected six dye slots for {actor['name']}")
    items = []
    for slot, mesh in enumerate(actor["visible"]):
        xyz, rot, scale = map(vec, mesh["world"])
        items.append(
            dict(
                index=index,
                actor=actor["name"],
                component=slot,
                asset=mesh["asset"],
                xyz=tuple(x - o + d for x, o, d in zip(xyz, origin, shift)),
                rot=rot,
                scale=scale,
                colors=colors,
                axes=basis(rot, scale),
            )
        )
    return items


def compare_meshes(group, expected, observed):
    pairs, extras = pair(expected, observed)
    aligned = [(i, pairs.get(i)) for i in range(len(expected))]
    aligned.extend((None, j) for j in sorted(extras))
    for i, j in aligned:
        a = expected[i] if i is not None else None
        b = observed[j] if j is not None else None
        both = a is not None and b is not None
        err = delta(a, b) if both else (None, None, None)
        x, r, s = (both and d <= limit for d, limit in zip(err, LIMITS))
        dye = both and a["colors"] == b["colors"]
        geom = x and r and s
        if not both:
            status = "extra" if a is None else "missing"
        else:
            status = "ok" if geom and dye else "mismatch"
        row = dict(
            zone=group["zone"],
            host=group["host"],
            shiftCm=json.dumps(group.get("shift", [0, 0, 0])),
            status=status,
            asset=(a or b)["asset"],
            **dict(zip(ERRORS, err)),
            positionOK=x,
            angleOK=r,
            scaleOK=s,
            colorsOK=dye,
            geometryOK=geom,
            fullOK=geom and dye,
        )
        for prefix, item in (("reference", a), ("trial", b)):
            for k in ("index", "actor", "component", "xyz", "rot", "scale", "colors"):
                v = item[k] if item else None
                row[prefix + "_" + k] = json.dumps(v) if isinstance(v, tuple) else v
        yield row


def summarize(rows):
    counts = Counter(row["status"] for row in rows)
    return dict(
        referenceMeshes=len(rows) - counts["extra"],
        visibleMeshes=len(rows) - counts["missing"],
        matchedAsset=counts["ok"] + counts["mismatch"],
        missing=counts["missing"],
        extra=counts["extra"],
        mismatch=counts["mismatch"],
        totals={key: sum(row[key] for row in rows) for key in TESTS},
        maxErrors={
            key: max((row[key] for row in rows if row[key] is not None), default=None)
            for key in ERRORS
        },
        passed=bool(rows) and counts["ok"] == len(rows),
    )


def compare(reference, trial, mapping, labels):
    sources, old_origin = index_actors(reference, "visualControl")
    targets, new_origin = index_actors(trial, "native")
    if not mapping["groups"] or set(sources) != set(range(len(labels))):
        raise ValueError("Empty group list or invalid reference zone labels")
    used_ids, used_hosts = set(), set()
    groups, rows, missing_hosts, invisible_hosts = [], [], [], []
    zones = defaultdict(list)
    for group in mapping["groups"]:
        host, ids, zone = group["host"], group["sourceIds"], group["zone"]
        shift = vec(group.get("shift", [0, 0, 0]))
        if type(host) is not int or host < 0 or host in used_hosts:
            raise ValueError(f"Invalid or duplicate host {host}")
        if (
            not isinstance(ids, list)
            or not ids
            or not isinstance(zone, str)
            or not zone
        ):
            raise ValueError(f"Invalid group for host {host}")
        used_hosts.add(host)
        expected = []
        for i in ids:
            if type(i) is not int or i not in sources or i in used_ids:
                raise ValueError(f"Unknown or reused original index {i} on host {host}")
            used_ids.add(i)
            items = meshes(i, sources[i], old_origin, shift)
            if not items:
                raise ValueError(f"Original {i} has no visible meshes")
            expected.extend(items)
        seen = meshes(host, targets.get(host), new_origin)
        if host not in targets:
            missing_hosts.append(host)
        elif not seen:
            invisible_hosts.append(host)
        part = list(compare_meshes(group, expected, seen))
        groups.append(
            dict(host=host, sourceIds=ids, zone=zone, shift=shift, **summarize(part))
        )
        rows.extend(part)
        zones[zone].extend(part)

    # Use the reference zone names, not the manifest labels. Groups may span
    # more than one source zone. Unmapped trial scenery never enters pairing.
    sections = defaultdict(set)
    complete = defaultdict(set)
    for i, label in enumerate(labels):
        sections[label.split(" · ")[0]].add(i)
    for row in rows:
        i = row["reference_index"]
        if i is not None:
            complete[i].add(row["fullOK"])
    coverage = {}
    for name, indices in sections.items():
        selection = indices & used_ids
        if selection or name in ("左翼", "右翼", "听潮尾廊", "栈桥"):
            coverage[name] = dict(
                available=len(indices),
                selected=len(selection),
                unselected=sorted(indices - used_ids),
                fullOK=sum(complete[i] == {True} for i in selection),
            )
    report = dict(
        limits=dict(zip(ERRORS, LIMITS)),
        hostCount=len(groups),
        selectedActors=len(used_ids),
        missingHosts=missing_hosts,
        invisibleHosts=invisible_hosts,
        coverage=coverage,
        **summarize(rows),
        zones={label: summarize(part) for label, part in zones.items()},
        groups=groups,
    )
    return report, rows


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("trial", type=Path)
    folder = cli.parse_args().trial
    raw = {
        "reference": REFERENCE.read_bytes(),
        "trial": (folder / "native/audit.json").read_bytes(),
        "mapping": (folder / "tide.json").read_bytes(),
        "labels": ZONES.read_bytes(),
    }
    args = {key: json.loads(blob) for key, blob in raw.items()}
    args["labels"] = args["labels"]["zones"]
    report, rows = compare(**args)
    report.update({k + "Sha256": sha256(v).hexdigest() for k, v in raw.items()})
    with (folder / "tide-compare.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as file:
        table = csv.DictWriter(file, fieldnames=list(rows[0]))
        table.writeheader()
        table.writerows(rows)
    (folder / "tide-compare.json").write_text(
        json.dumps(report, indent=2, allow_nan=False, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                k: v
                for k, v in report.items()
                if k not in ("groups", "zones", "coverage")
            }
        )
    )
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
