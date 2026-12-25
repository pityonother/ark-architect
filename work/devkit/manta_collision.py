"""Read-only encroachment probes. Never used to place an actor via the hammer."""

from collections import Counter
import unreal as u
from cq_set import save, read


def collision(o):
    o.guard()
    assert o.progress["status"] == "done" and o.handle is None
    assert (
        len(o.actors) == 1982
        and not u.GameplayStatics.get_game_mode(
            o.world
        ).disable_structure_placement_collision
    )
    ids = {a.get_name(): i for i, a in enumerate(o.actors)}
    zones = read(o.base.parents[2] / "manta" / "zones.json")["zones"]
    rows = []
    for i, a in enumerate(o.actors):
        cdo = u.get_default_object(a.get_class())
        p = a.get_actor_location()
        r = a.get_actor_rotation()
        clear = cdo.check_not_encroaching(o.pc, p, r, None, None, a)
        actual = a.check_not_encroaching(o.pc, p, r, None)
        free = cdo.check_not_encroaching(o.pc, p + u.Vector(0, 0, 4100), r, None)
        colliding = []
        visible_collision = []
        hits = set()
        for c in a.get_components_by_class(u.StaticMeshComponent):
            if (
                not c.static_mesh
                or c.get_collision_enabled() == u.CollisionEnabled.NO_COLLISION
            ):
                continue
            colliding.append(c.static_mesh.get_name())
            if c.is_visible() and not c.hidden_in_game:
                visible_collision.append(c.static_mesh.get_name())
            if not clear:
                contacts = (
                    u.SystemLibrary.component_overlap_actors(
                        c,
                        c.get_world_transform(),
                        [u.ObjectTypeQuery.ECC_STRUCTURE],
                        u.PrimalStructure,
                        [a],
                    )
                    or []
                )
                hits.update(ids[x.get_name()] for x in contacts if x.get_name() in ids)
        rows.append(
            dict(
                index=i,
                zone=zones[i],
                clear=clear,
                actual=actual,
                free=free,
                colliders=colliding,
                visibleCollision=visible_collision,
                near=sorted(hits),
            )
        )

    def summary(group):
        return dict(
            n=len(group),
            blocked=sum(not x["clear"] for x in group),
            disagree=sum(x["actual"] != x["clear"] for x in group),
            notClearAtAltitude=sum(not x["free"] for x in group),
            visibleCollision=sum(bool(x["visibleCollision"]) for x in group),
            byZone=dict(Counter(x["zone"] for x in group if not x["clear"])),
        )

    stats = {
        k: summary([x for x in rows if not k or x["zone"].startswith(k)])
        for k in ("", "左翼", "右翼")
    }
    save(o.base / "collision.json", dict(stats=stats, rows=rows))
    return stats


def isolate(o):
    """Leave the test world untouched; vary only the exclusion arguments on each query."""
    import itertools

    rows = read(o.base / "collision.json")["rows"]

    def verify(i):
        a = o.actors[i]
        p = a.get_actor_location()
        r = a.get_actor_rotation()
        for n in (1, 2):
            good = []
            for js in itertools.combinations(rows[i]["near"], n):
                if a.check_not_encroaching(
                    o.pc,
                    p,
                    r,
                    None,
                    o.actors[js[0]],
                    o.actors[js[1]] if n == 2 else None,
                    False,
                    False,
                    True,
                ):
                    good.append([j + 1 for j in js])
            if good:
                return good
        return []

    d = {
        i + 1: verify(i)
        for i, row in enumerate(rows)
        if row["zone"].startswith(("左翼", "右翼")) and not row["clear"]
    }
    save(o.base / "wing-pairs.json", d)
    return d


def scale_test(o):
    """Only for the separate photographic control. Never edit hammer actors."""
    o.guard()
    assert (
        o.handle is None
        and len(o.actors) == 1982
        and read(o.base / "audit.json")["meta"]["mode"] == "visualControl"
    )
    c = o.state["cdo"]
    selected = [
        (i, a, a.skin_persistent_data.copy())
        for i, a in enumerate(o.actors)
        if any(v.startswith("BSE^") for v in a.skin_persistent_data.string_params)
    ]
    assert len(selected) == 1236

    def check():
        return [
            i
            for i, a in enumerate(o.actors)
            if not a.check_not_encroaching(
                o.pc, a.get_actor_location(), a.get_actor_rotation(), None
            )
        ]

    def size(a):
        return [
            tuple(x.get_world_transform().to_tuple()[2].to_tuple())
            for x in a.get_components_by_class(u.StaticMeshComponent)
            if x.static_mesh and x.is_visible() and not x.hidden_in_game
        ]

    original = check()
    before = [size(a) for i, a, m in selected]
    try:
        for i, a, m in selected:
            tmp = m.copy()
            tmp.string_params = [s for s in m.string_params if not s.startswith("BSE^")]
            a.skin_persistent_data = tmp
            c.call_method("ScaleSkin", args=(a,))
        unit = check()
        changed = sum(b != size(a) for b, (i, a, m) in zip(before, selected))
    finally:
        for i, a, m in selected:
            a.skin_persistent_data = m
            c.call_method("ScaleSkin", args=(a,))
    after = check()
    assert before == [size(a) for i, a, m in selected] and after == original
    save(
        o.base / "collision-scale.json",
        dict(original=original, unit=unit, restored=after, changed=changed),
    )
    return [len(unit), len(original), changed, len(set(original) ^ set(unit))]
