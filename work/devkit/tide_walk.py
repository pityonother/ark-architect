"""Read-only PIE probe for authored walkways, relative to the first hammer.

Run via manta_lab.py pie SESSION work/devkit/tide_walk.py after construction.
The character stays in place. This checks floor and capsule clearance, not
pathfinding, jump/step-up manoeuvres, or player input.
"""

# ruff: noqa: F821
import builtins
import hashlib
import json
import math
import traceback


def resample(points, spacing=30.0):
    if len(points) < 2 or any(
        len(p) != 3 or not all(math.isfinite(c) for c in p) for p in points
    ):
        raise ValueError("Each route needs at least two finite xyz points")
    yield points[0]
    for a, b in zip(points, points[1:]):
        steps = math.ceil(math.dist(a, b) / spacing)
        for i in range(1, steps + 1):
            yield [x + (y - x) * i / steps for x, y in zip(a, b)]


def hit_info(hit):
    # HitResult native break helpers differ between editor builds. Never infer
    # clear space from inability to decode optional actor/component names.
    if hit is None:
        return {}
    try:
        bits = hit.to_tuple()
        names = [o.get_name() for o in bits if hasattr(o, "get_name")]
        if names:
            return dict(objects=names)
    except Exception:
        pass
    try:
        return dict(hit=hit.export_text()[:650])
    except Exception:
        return dict(hit=str(hit)[:200])


def examine(t, report, probe="walk"):
    data = (t.folder / (probe + "-paths.json")).read_bytes()
    routes = json.loads(data)["routes"]
    if not routes or len({r["id"] for r in routes}) != len(routes):
        raise ValueError("Routes must be nonempty and IDs unique")
    base_xyz = t.completed[0]["origin"]
    origin = u.Vector(*base_xyz)
    pawn = t.pawn
    move = pawn.get_component_by_class(u.CharacterMovementComponent)
    cap = pawn.get_component_by_class(u.CapsuleComponent)
    radius, half = cap.get_scaled_capsule_size()
    if not 0 < radius <= half:
        raise ValueError("Invalid scaled player capsule")
    # ARK's PlayerPawn channel differs from UE's generic Pawn. If runtime
    # changes have marked the component Custom, use the configured ASA profile.
    actual = str(cap.get_collision_profile_name())
    channel = str(cap.get_collision_object_type())
    profile = actual
    if actual.lower() in ("", "custom", "none", "custom..."):
        if "PLAYER_PAWN" not in channel:
            raise ValueError(f"Unrecognised player channel {channel}")
        profile = "PlayerPawnCapsule"
    debug = u.DrawDebugTrace.NONE
    lift = 2.15
    # Keep the top of the floor probe below normal corridor ceilings. Check
    # both line and sweep distances against the intended storey, never the
    # coincident floor one level down.
    headroom, depth, tolerance = 55.0, 115.0, 50.0
    report.update(
        inputSha256=hashlib.sha256(data).hexdigest(),
        trial=t.folder.name,
        origin=base_xyz,
        stepCm=30.0,
        toleranceCm=tolerance,
        radius=radius,
        halfHeight=half,
        liftCm=lift,
        channel=channel,
        profile=profile,
        playerProfile=actual,
        engine=t.payload["engine"],
        routes=[],
    )

    def capsule(a, b):
        hit = u.SystemLibrary.capsule_trace_single_by_profile(
            pawn, a, b, radius, half, profile, False, [pawn], debug, True
        )
        if isinstance(hit, tuple):
            if len(hit) == 2 and isinstance(hit[0], bool):
                return hit[1] if hit[0] else None
            raise TypeError(f"Unexpected profile trace result {hit!r}")
        return hit

    def sample(x, y, z):
        start = origin + u.Vector(x, y, z + headroom + half)
        floor = move.compute_floor_distance(start, depth, depth, radius)
        distance = floor.line_dist if floor.line_trace else floor.floor_dist
        foot = z + headroom - distance
        rec = dict(
            xyz=[x, y, z],
            blocking=bool(floor.blocking_hit),
            walkableFloor=bool(floor.walkable_floor),
            line=bool(floor.line_trace),
            surfaceZ=foot if floor.blocking_hit else None,
        )
        # The profile must itself detect the floor. Invalid profiles returning
        # empty traces must never yield a successful clearance result.
        center = origin + u.Vector(x, y, foot + half + lift)
        if not floor.blocking_hit or not floor.walkable_floor:
            rec.update(reason="noWalkableFloor", **hit_info(floor.hit_result))
        elif abs(foot - z) > tolerance or distance < 0:
            rec.update(reason="unexpectedLevel", **hit_info(floor.hit_result))
        elif capsule(center, center - u.Vector(0, 0, 15)) is None:
            rec.update(reason="profileMissedFloor", **hit_info(floor.hit_result))
        rec["ok"] = "reason" not in rec
        return rec, center if rec["ok"] else None

    for route in routes:
        points, sweeps, failures = [], [], []
        row = dict(id=route["id"], points=points, sweeps=sweeps, failures=failures)
        report["routes"].append(row)
        prev = None
        for i, p in enumerate(resample(route["points"])):
            node, center = sample(*p)
            points.append(node)
            if not node["ok"]:
                failures.append(dict(point=i, reason=node["reason"]))
            if i:
                edge = dict(start=i - 1, end=i)
                if prev is None or center is None:
                    edge.update(reason="missingEndpoint")
                else:
                    hit = capsule(prev, center)
                    if hit is not None:
                        edge.update(reason="blocked", **hit_info(hit))
                        failures.append(dict(segment=i - 1, reason="blocked"))
                edge["clear"] = "reason" not in edge
                sweeps.append(edge)
            prev = center
        if not sweeps:
            raise ValueError(f"Zero length route {row['id']}")
        row.update(
            samples=len(points),
            walkable=sum(p["ok"] for p in points),
            segments=len(sweeps),
            clear=sum(e["clear"] for e in sweeps),
            passed=not failures,
        )
    report["passed"] = all(r["passed"] for r in report["routes"])


def run_walk_probe(probe="walk"):
    t = builtins.rayTrial
    if not (
        t.world == world
        and t.folder.parent == folder
        and t.progress["done"]
        and t.payload["state"] == "complete"
        and t.completed
        and not any(abs(v) > 0.01 for v in t.completed[0]["rotation"])
    ):
        raise RuntimeError(
            "Require a completed hammer run in the owned PIE at zero rotation"
        )
    assert probe in ("walk", "link", "steps")
    path = t.folder / (probe + "-report.json")
    report = dict(passed=False)
    try:
        examine(t, report, probe)
    except Exception:
        report.update(passed=False, error=traceback.format_exc())
        return dict(passed=False, error=report["error"][-900:])
    finally:
        path.write_text(
            json.dumps(report, ensure_ascii=False, allow_nan=False), encoding="utf8"
        )
    return dict(
        passed=report["passed"],
        profile=report["profile"],
        routes=[
            dict(
                id=r["id"],
                floor=[r["walkable"], r["samples"]],
                clearance=[r["clear"], r["segments"]],
                first=r["failures"][:1],
            )
            for r in report["routes"]
        ],
    )


RESULT = run_walk_probe(globals().get("tide_probe", "walk"))
