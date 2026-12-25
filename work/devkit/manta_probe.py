"""Side-effect-free placement diagnostics on an idle TestMapArea template.

Call manta_probe(trial) before releasing the PARTIAL template. Results are
rechecks at the current pawn pose, not per-attempt error messages. A positive
IsAllowedToBuild return is only a placement pass, not confirmation of a build.
The control query alters only a new temporary FPlacementData. It never feeds a
build request, changes an entry, moves the player, or alters a world setting.
"""


def sweep(trial):
    """Scan the original base row, changing only the candidate Z of the probe."""
    import unreal as u
    import scene

    o = trial
    assert o.folder.name == "run1" and o.progress["done"]
    o.check_world()
    ents = list(o.tool.template_data.entries)
    d = {}
    for idx in [
        21,
        24,
        27,
        30,
        33,
        36,
        39,
        42,
        45,
        48,
        51,
        54,
        57,
        60,
        63,
        66,
        69,
        72,
        75,
        78,
    ]:
        k = o.mapping.index(o.plan["ids"].index(idx))
        e = ents[k]
        cdo = u.get_default_object(e.structure)
        loc = o.tool.get_actor_location() + e.loc
        vals = []
        for z in range(120, 241, 5):
            r, h = _ray_placement(
                u, o.pc, o.tool, k, e, u.Vector(loc.x, loc.y, o.base[2] + z), cdo
            )
            if r != -3:
                vals.append(
                    [z, r, round(h.adjusted_location.z - o.base[2], 3), bool(h.snapped)]
                )
        d[idx] = vals
    scene.write(o.folder, "sweep.json", d)
    return d


def _ray_read(obj, field, default=None):
    try:
        return getattr(obj, field)
    except (AttributeError, RuntimeError):
        try:
            return obj.get_editor_property(field)
        except Exception:
            return default


def _ray_path(actor):
    return actor.get_path_name() if actor else None


def _ray_reason(cdo, code):
    if code > 0:
        return ""
    # This wrapper takes ReasonVal and handles per-class overrides internally.
    fn = getattr(cdo, "bp_get_cant_build_reason_string", None)
    try:
        value = (
            fn(code)
            if fn
            else cdo.call_method("BPGetCantBuildReasonString", args=(code,))
        )
        return str(value or "").strip()
    except Exception:
        return ""


def _ray_placement(u, pc, tool, index, e, location, cdo, contrast=False):
    p = u.PlacementData()
    if contrast:
        # FPlacementData +0xa0 bit 1, used by IsAllowedToBuild +0x1540 in
        # the local 5.8 build. Do not modify the actual server placement data.
        try:
            p.disable_encroachment_check = True
        except Exception:
            p.import_text("(bDisableEncroachmentCheck=True)")
        if not _ray_read(p, "disable_encroachment_check"):
            raise ValueError("Unable to verify temporary encroachment flag")
    p.template_structure, p.template_index = tool, index
    p.adjusted_location, p.adjusted_rotation = location, e.rot
    code, data = cdo.is_allowed_to_build(
        pc, location, e.rot, p, False, u.Rotator(), True, True, None
    )
    return int(code), data


def _ray_eligible(tool, pc, index):
    # CheckItemsQuick=False, UpdateItemQtys=False, IsServer=True, ShowErrorMsg=False.
    # A bool UFunction with out parameters can be wrapped as None on rejection.
    result = tool.can_build_template_entry(pc, index, False, False, True, False)
    if isinstance(result, tuple):
        if result and isinstance(result[0], bool):
            return result[0]
        return bool(result) and result[0] is not None
    return result if isinstance(result, bool) else result is not None


def _ray_category(code, eligible, control):
    # In this build +0x07BE/+0x1510 reject an invalid or missing required snap.
    # +0x2597 is the failure exit after GetNearbyFoundation, including retry.
    if eligible:
        return "eligible"
    if code > 0:
        return "placementPassed"
    if code == -3:
        return "snap"
    if code == -5:
        return "foundation"
    if code == -4:
        return "floor"
    if code == -2:
        # Several other branches also return -2, including blueprint rejection.
        if control is not None and control > 0:
            return "encroachment"
        if control is not None and control != code:
            return "encroachmentAndOther"
        return "obstructedUnresolved"
    return "other"


def manta_probe(trial, game_indices=None):
    """Return per-entry native diagnostics for unbuilt upload indices only."""
    import unreal as ue
    from collections import Counter
    import math

    trial.check_world()
    tool, preview, pc = trial.tool, trial.preview, trial.pc
    if (
        not trial.ops.is_valid(tool)
        or tool == preview
        or tool.get_world() != trial.world
    ):
        raise ValueError("Expected this trial's placed template")
    if any(t.is_auto_building or t.is_auto_skinning for t in (tool, preview)):
        raise ValueError("Wait until the hammer is idle before probing")
    origin = tool.get_actor_location()
    if any(abs(a) > 0.01 for a in tool.get_actor_rotation().to_tuple()):
        raise ValueError("White Ray diagnostics require the unrotated test anchor")
    before = list(tool.built_indices)
    built = set(before)
    disabled = set(_ray_read(tool, "disabled_indices", ()))
    actors, ids = tool.built_structures, trial.plan["ids"]
    entries = tool.template_data.entries
    if len(entries) != len(trial.mapping) or len(ids) != len(entries):
        raise ValueError("Unmatched upload mapping")
    by_name = {
        _ray_path(actors[i]): ids[trial.mapping[i]]
        for i in before
        if i in actors and actors[i] and trial.ops.is_valid(actors[i])
    }
    indices = sorted(
        set(range(len(entries)) if game_indices is None else game_indices) - built
    )
    if indices and (indices[0] < 0 or indices[-1] >= len(entries)):
        raise ValueError("Invalid hammer index")
    pawn = trial.pawn.get_actor_location().to_tuple()
    issues, failures = [], []
    for i in indices:
        e, file_index = entries[i], trial.mapping[i]
        cdo = ue.get_default_object(e.structure)
        loc = origin + e.loc
        allowed = _ray_eligible(tool, pc, i)
        code, hit = _ray_placement(ue, pc, tool, i, e, loc, cdo)
        ctrl = None
        if code == -2 and not failures:
            try:
                ctrl, contrast = _ray_placement(ue, pc, tool, i, e, loc, cdo, True)
                if _ray_read(contrast, "disable_encroachment_check") is False:
                    ctrl = None
                    failures.append("Engine cleared the diagnostic placement flag")
            except Exception as exc:
                failures.append(str(exc))
        parent = _ray_path(hit.parent_structure)
        floor = _ray_path(_ray_read(hit, "floor_hit_actor"))
        text = _ray_reason(cdo, code)
        bucket = _ray_category(code, allowed, ctrl)
        issues.append(
            dict(
                index=ids[file_index],
                fileIndex=file_index,
                gameIndex=i,
                structure=_ray_path(e.structure),
                disabled=i in disabled,
                code=code,
                nativeReason=text,
                reason=text or bucket,
                category=bucket,
                eligible=allowed,
                snap=bool(hit.snapped),
                parent=parent,
                parentIndex=by_name.get(parent),
                floor=floor,
                floorIndex=by_name.get(floor),
                parentPoint=int(hit.their_snap_to_index),
                childPoint=int(hit.my_snap_to_index),
                forcedFloor=_ray_path(
                    _ray_read(hit, "force_placed_on_floor_parent_structure")
                ),
                replaces=_ray_path(_ray_read(hit, "replaces_structure")),
                distanceCm=round(math.dist(loc.to_tuple(), pawn), 3),
                adjustedDeltaCm=round(
                    math.dist(hit.adjusted_location.to_tuple(), loc.to_tuple()), 4
                ),
                skipEncroachmentCode=ctrl,
                skipEncroachmentReason=_ray_reason(cdo, ctrl)
                if ctrl is not None
                else None,
                acceptsUnflipped=None,
            )
        )
    trial.check_world()
    if list(tool.built_indices) != before or disabled != set(
        _ray_read(tool, "disabled_indices", ())
    ):
        raise ValueError("Hammer state changed during queries")
    return dict(
        built=len(built),
        count=len(entries),
        checked=len(issues),
        player=pawn,
        rotation=pc.get_control_rotation().to_tuple(),
        origin=origin.to_tuple(),
        codes=dict(Counter(q["code"] for q in issues)),
        categories=dict(Counter(q["category"] for q in issues)),
        contrastErrors=failures,
        issues=issues,
    )
