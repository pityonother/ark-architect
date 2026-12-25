"""Read the workshop file as-is, then check the same positions under Atelier."""

from collections import Counter
import json
import unreal as U

T = U.PrimalStructureTemplate


def key(e):
    return (e["structure"], *(round(e["loc"][k], 2) for k in "xyz"))


def audit(base, folder, unified):
    raw = base.parent / "manta" / "WhiteRay.template"
    src = base / "unified.json" if unified else base.parent / "manta" / "manta.json"
    data = json.loads(src.read_text("utf-8-sig"))
    rows = data["entries"]
    info = {}

    def record(label, obj):
        if not obj:
            info[label] = None
            return
        fresh = json.loads(T.export_template_to_string(obj))
        kept = Counter(map(key, fresh["entries"]))
        missing = []
        for i, e in enumerate(rows):
            k = key(e)
            if not kept[k]:
                missing.append(i)
            else:
                kept[k] -= 1
        limit = [
            i
            for i, e in enumerate(rows)
            if abs(e["loc"]["x"]) > 4500
            or abs(e["loc"]["y"]) > 4500
            or abs(e["loc"]["z"]) > 6000
        ]
        info[label] = dict(
            count=len(obj.entries),
            invalidStructures=obj.invalid_structure_count,
            invalidSkins=obj.invalid_skin_count,
            missing=missing,
            limit=limit,
            same=missing == limit,
            rawMatch=fresh == data,
        )
        (folder / (label + ".json")).write_text(
            json.dumps(fresh, ensure_ascii=False), encoding="utf8"
        )

    if not unified:
        record("stockFile", T.load_template(str(raw)))
    prefix = "atelier" if unified else "source"
    text = T.import_template_from_string(json.dumps(data, ensure_ascii=False))
    record(prefix + "Import", text)
    if text and len(text.entries):
        file = folder / (prefix + "Roundtrip.template")
        file.write_bytes(bytes(T.compress_template(text)))
        record(prefix + "Reload", T.load_template(str(file)))
    (folder / (prefix + "Check.json")).write_text(json.dumps(info), encoding="utf8")
    return {
        k: (
            {j: (len(t) if isinstance(t, list) else t) for j, t in v.items()}
            if v
            else None
        )
        for k, v in info.items()
    }
