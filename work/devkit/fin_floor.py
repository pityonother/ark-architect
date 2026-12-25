"""Read-only player collision sampling from manta_lab.py pie after capture."""

# ruff: noqa: F821
import builtins
import collections
import json

t = builtins.rayTrial
d = folder.parent.parent / "fin"
assert (
    t.progress["phase"] == "complete" and t.world == world and t.folder.parent == folder
)
count = t.payload["total"]
assert count in (61, 417)
m = t.pawn.get_component_by_class(u.CharacterMovementComponent)
r, h = t.pawn.get_component_by_class(u.CapsuleComponent).get_scaled_capsule_size()
z = json.loads((d.parent / "manta/zones.json").read_bytes())["zones"]
es = json.loads((d.parent / "manta/manta.json").read_bytes())["entries"]
o = u.Vector(*t.completed[0]["origin"])
dx = 1200 if count == 61 else 0


def sweep(i, x, y, z):
    start = o + u.Vector(x + dx, y, z + 210 + h)
    res = m.compute_floor_distance(start, 380, 380, r)
    return dict(
        id=i,
        x=x,
        y=y,
        z=z,
        block=res.blocking_hit,
        walkable=res.walkable_floor,
        distance=res.floor_dist,
    )


q = [sweep(i, **e["loc"]) for i, e in enumerate(es) if z[i] == "左翼 · 白瓷覆羽"]
control = [sweep(-1, -1200, yy, 1550) for yy in (-300, 0, 300)]
report = dict(radius=r, halfHeight=h, range=380, control=control, wing=q)
(t.folder / "floor.json").write_text(json.dumps(report), encoding="utf8")

pcap = t.pawn.get_component_by_class(u.CapsuleComponent)
ch = pcap.get_collision_object_type()
counts = collections.Counter()
rows = []
for a in t.structures():
    for c in a.get_components_by_class(u.StaticMeshComponent):
        m = c.static_mesh
        if not m or not c.is_visible() or c.hidden_in_game:
            continue
        state = [
            str(c.get_collision_enabled()),
            str(c.get_collision_response_to_channel(ch)),
            str(pcap.get_collision_response_to_channel(c.get_collision_object_type())),
        ]
        group = "box" if "DecorBox" in a.get_name() else "frame"
        counts[group + " " + str(state)] += 1
        rows.append(
            [
                group,
                a.get_name(),
                m.get_path_name(),
                a.get_actor_enable_collision(),
                *state,
            ]
        )
(t.folder / "player-collision.json").write_text(
    json.dumps(dict(channel=str(ch), counts=counts, rows=rows)), encoding="utf8"
)

RESULT = dict(
    wing=len(q),
    blocked=sum(v["block"] for v in q),
    walkable=sum(v["walkable"] for v in q),
    control=control,
    collisions=dict(counts),
)
