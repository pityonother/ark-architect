"""Check every completed actor again after photographing the two passes."""

# ruff: noqa: F821
import builtins
import json

t = builtins.rayTrial
assert (
    t.folder.parent == folder and t.world == world and t.payload["state"] == "complete"
)
assert all(
    json.loads((t.folder / profile / "progress.json").read_bytes())["restored"]
    for profile in ["native", "moon"]
)
actors = [a for a in t.structures() if a and u.SystemLibrary.is_valid(a)]
a = {v.get_name() for v in actors}
names = set(json.loads((t.folder / "names.json").read_bytes()).values())
result = dict(
    live=len(a),
    expected=len(names),
    missing=sorted(names - a),
    unexpected=sorted(a - names),
    afterPhotos=True,
)
(t.folder / "stability.json").write_text(json.dumps(result), encoding="utf8")
RESULT = result
