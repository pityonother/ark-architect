"""Check a finished one-theme PIE run without inferring a model from a VRT number."""

from collections import Counter, defaultdict
import json
import math
from pathlib import Path

if __package__:
    from .atelier_plan import BY_CLASS, SKIN
else:
    from atelier_plan import BY_CLASS, SKIN


def read(path):
    return Path(path).read_text("utf-8-sig")


def axes(rot):
    # UE FRotator basis. Rotator.to_tuple() reports roll, pitch, yaw.
    r, p, y = map(math.radians, rot)
    cr, cp, cy = map(math.cos, (r, p, y))
    sr, sp, sy = map(math.sin, (r, p, y))
    return (
        (cp * cy, cp * sy, sp),
        (sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp),
        (-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp),
    )


def component_matches(c, target, box):
    if c["asset"] != target["mesh"]:
        return False
    position, rot, scale = c["local"]
    pitch, yaw, roll = target["rot"]

    # The decor-box attachment frame maps the component's Z to box X.
    def attach(v):
        x, y, z = v
        return (z, y, -x) if box else v

    return (
        math.dist(position, attach(target["loc"])) < 0.1
        and math.dist(target["scale"], scale) < 0.001
        and all(
            math.dist(a, attach(b)) < 0.001
            for a, b in zip(axes(rot), axes((roll, pitch, yaw)), strict=True)
        )
    )


def verify_components(visible, expected, box):
    todo = list(visible)
    for target in expected:
        hit = next(
            (i for i, c in enumerate(todo) if component_matches(c, target, box)), None
        )
        if hit is None:
            return False
        todo.pop(hit)
    return not todo


def same_value(actual, target):
    if isinstance(target, str):
        return actual == target
    if isinstance(target, (list, tuple)):
        return (
            isinstance(actual, (list, tuple))
            and len(target) == len(actual)
            and all(same_value(a, t) for a, t in zip(actual, target))
        )
    return isinstance(actual, (float, int)) and math.isclose(
        target, actual, rel_tol=1e-5, abs_tol=1e-5
    )


def analyze(folder, spec):
    folder = Path(folder)
    scene = json.loads(read(folder / "scene.json"))
    if (
        scene["state"] != "complete"
        or scene["diagnostic"]
        or not scene["defaultCollision"]
    ):
        raise ValueError("Run was incomplete or placement collision was overridden")
    (stage,) = scene["stages"]
    if not (
        stage["flags"]["build"]
        and not stage["flags"]["apply"]
        and stage["selected"]
        and stage["accepted"]
        and stage["menu"]["hasTemplate"]
        and not stage["menu"]["unowned"]
        and not stage["invalidSkins"]
    ):
        raise ValueError("Wrong completion path or skin unavailable")
    checks = scene["unified"]
    model = json.loads(read(folder / "job.json"))["parts"][0]["template"]["entries"]
    actual = json.loads(read(folder / "appearances.json"))
    if len(actual) != len(model) or sorted(a["id"] for a in actual) != list(
        range(len(model))
    ):
        raise ValueError("Missing or duplicate live records")
    slots = defaultdict(list)
    if (folder / "slots.json").is_file():
        for entry in json.loads(read(folder / "slots.json")):
            slots[entry["id"]].append(entry)
    summary = Counter()
    providers = Counter()
    selected = set()
    rows = []
    for obs in actual:
        i = obs["id"]
        base = model[i]
        tag = BY_CLASS[base["structure"]]
        (string,) = base["skinData"]["stringParams"]
        if not string.startswith("VRT^") or int(string[4:]) < 1 or base["skin"] != SKIN:
            raise ValueError((i, string))
        number = int(string[4:])
        label, expected = spec[tag][number - 1]
        selected.add((tag, number))
        targets = [e["mesh"] for e in expected]
        seen = obs["actor"]["visibleMeshes"]
        match = Counter(targets) == Counter(seen) and verify_components(
            obs["actor"]["visible"], expected, tag == "DecorBox_Small"
        )
        data = (
            obs["match"]
            and obs["stable"]
            and obs["measured"]
            == [base["skin"], base["skinId"], base["skinVariant"], base["skinData"]]
        )
        summary["meshes"] += len(seen)
        summary["matchedModels"] += int(match)
        summary["matchedData"] += int(data)
        summary["boxes"] += int(tag == "DecorBox_Small")
        summary["matchedBoxes"] += int(tag == "DecorBox_Small" and match and data)
        summary["materialSlots"] += len(obs["materials"])
        materials = []
        failures = []
        expected_override = {}
        expected_params = {}
        parameter_checks = []
        for c in expected:
            for slot, params in c.get("params", {}).items():
                expected_params[c["mesh"], int(slot)] = params
            for j, p in enumerate(c["materials"]):
                if p:
                    expected_override[c["mesh"], j] = p
        for ref in obs["materials"]:
            k = (ref["mesh"], ref["slot"])
            got = ref.get("parent") or ref["material"] or ""
            providers[got.split("/")[1] if got.startswith("/") else "?"] += 1
            materials.append(got)
            if k in expected_override:
                summary["overrides"] += 1
                if expected_override[k] != got:
                    failures.append((k, expected_override[k], got))
                else:
                    summary["matchedOverrides"] += 1
            elif k[0].startswith(
                ("/DollhouseDeluxe/", "/SkinKAWGreenHouse/")
            ) and not got.startswith("/" + k[0].split("/")[1] + "/"):
                failures.append((k, "missing provider", got))
        if not set(expected_override).issubset(
            {(v["mesh"], v["slot"]) for v in obs["materials"]}
        ):
            failures.append("missing material slots")
        if slots:
            if Counter(c["mesh"] for c in slots[i]) != Counter(seen):
                failures.append("mesh changed after native save")
            comparables = []
            for c in slots[i]:
                for slot in c["slots"]:
                    k = c["mesh"], slot["index"]
                    want = expected_override.get(k) or next(iter(slot["source"]), None)
                    if not want or want not in slot["actual"]:
                        failures.append((k, want, slot["actual"]))
                    else:
                        summary["checkedSlots"] += 1
                    if slot.get("textures"):
                        summary["slotsWithTextures"] += 1
                    for kind, values in expected_params.get(k, {}).items():
                        found = slot.get("parameters", {}).get(kind, {})
                        for name, value in values.items():
                            actual_value = found.get(name)
                            ok = same_value(actual_value, value)
                            parameter_checks.append(
                                dict(
                                    mesh=k[0],
                                    slot=k[1],
                                    name=name,
                                    kind=kind,
                                    target=value,
                                    actual=actual_value,
                                    matched=ok,
                                )
                            )
                            summary["parameterChecks"] += 1
                            summary["parameterMatches"] += int(ok)
                            if not ok:
                                failures.append((k, name, value, actual_value))
                    comparables.append(k)
            if Counter(comparables) != Counter(
                (m["mesh"], m["slot"]) for m in obs["materials"]
            ):
                failures.append("slot counts changed")
        requested = sum(
            len(values)
            for groups in expected_params.values()
            for values in groups.values()
        )
        if len(parameter_checks) != requested:
            failures.append(("parameter coverage", requested, len(parameter_checks)))
        summary["materialFailures"] += len(failures)
        rows.append(
            dict(
                id=i,
                tag=tag,
                number=number,
                name=label,
                parameters=data,
                geometry=match,
                meshes=seen,
                expected=targets,
                materials=materials,
                parameterChecks=parameter_checks,
                issues=failures,
            )
        )
    total = len(model)
    result = dict(
        total=total,
        unique=len(selected),
        available=sum(map(len, spec.values())),
        **summary,
        materialProviders=dict(providers),
        saveMatches=checks["returnMatches"],
        autoOmitted=checks.get("autoOmitted", []),
        visits=[c["visited"] for c in stage.get("skinChecks", [])],
        maxCm=stage["comparison"]["maxPosition"],
        maxDegrees=stage["comparison"]["maxDegrees"],
        passed=checks["parametersVerified"]
        and bool(slots)
        and summary["checkedSlots"] == summary["materialSlots"]
        and not summary["materialFailures"]
        and summary["matchedModels"]
        == summary["matchedData"]
        == stage["comparison"]["matched"]
        == total,
    )
    return dict(summary=result, rows=rows)


if __name__ == "__main__":
    import sys

    folder = Path(sys.argv[1])
    report = analyze(folder, json.loads(read(sys.argv[2])))
    print(json.dumps(report["summary"], ensure_ascii=False))
    (folder / "checked.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), "utf8"
    )
    if not report["summary"]["passed"]:
        print(
            [
                (o["id"], o["issues"][:2])
                for o in report["rows"]
                if o["issues"] or not o["geometry"]
            ][:4]
        )
        sys.exit(1)
