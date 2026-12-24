"""Collect resolved material parents, defaults and texture parameter references in live PIE."""

import json
import unreal as u


def parameter_snapshot(mat):
    # Probe only names in the two verified provider fixtures. Read from the
    # live MID rather than copying expected values or tracing a parent.
    result = {}
    for kind, names in (
        (
            "FloatParams",
            ("Roughness - Max", "Roughness - Min", "Specular", "UV Tiling"),
        ),
        ("ColorParams", ("Color0", "Albedo", "Color5")),
        ("TextureParams", ("AO Map",)),
    ):
        for key in names:
            try:
                if kind == "FloatParams":
                    value = mat.get_scalar_parameter_value(key)
                elif kind == "ColorParams":
                    v = mat.get_vector_parameter_value(key)
                    value = [v.r, v.g, v.b, v.a]
                else:
                    texture = mat.get_texture_parameter_value(key)
                    value = texture.get_path_name() if texture else None
                if value is not None:
                    result.setdefault(kind, {})[key] = value
            except Exception:
                continue
    return result


def chain(mat):
    out = []
    while mat is not None:
        name = mat.get_path_name()
        if name in out or len(out) > 6:
            break
        out.append(name)
        if not isinstance(mat, u.MaterialInstance):
            break
        try:
            mat = mat.get_editor_property("parent")
        except Exception:
            break
    return out


def observe(owned_world, folder, run):
    rows = json.loads((folder / run / "appearances.json").read_text("utf8"))
    by_name = {
        o.get_name(): o
        for o in u.GameplayStatics.get_all_actors_of_class(
            owned_world, u.PrimalStructure
        )
    }
    report = []
    for row in rows:
        obj = by_name[row["actor"]["name"]]
        for c in obj.get_components_by_class(u.StaticMeshComponent):
            mesh = c.static_mesh
            if not mesh or c.hidden_in_game or not c.is_visible():
                continue
            slots = []
            for i, mat in enumerate(c.get_materials()):
                source = mesh.get_material(i)
                slot = dict(index=i, source=chain(source), actual=chain(mat))
                if isinstance(mat, u.MaterialInstanceDynamic):
                    slot["parameters"] = parameter_snapshot(mat)
                tex = {}
                if isinstance(mat, u.MaterialInstance):
                    for key in [
                        "Albedo Map",
                        "Base Color",
                        "Albedo",
                        "Diffuse",
                        "BaseColor",
                        "Normal Map",
                    ]:
                        try:
                            t = mat.get_texture_parameter_value(key)
                        except Exception:
                            break
                        if t:
                            tex[key] = t.get_path_name()
                if tex:
                    slot["textures"] = tex
                slots.append(slot)
            report.append(dict(id=row["id"], mesh=mesh.get_path_name(), slots=slots))
    (folder / run / "slots.json").write_text(json.dumps(report, indent=2))
    return dict(
        count=len(report), slots=sum(len(e["slots"]) for e in report), last=report[-1]
    )
