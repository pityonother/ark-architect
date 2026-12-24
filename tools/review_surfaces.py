"""Replay recorded Changqing views in an isolated, packaged ARK Architect.

python -B tools/review_surfaces.py --exe "path/to/ARK Architect.exe" --dest "work/output/reshoot" --quick
Add --windmill "path/to/recolored.template" to include the alternate windmill.
"""

import argparse
import json
import math
import shutil
import subprocess
from collections import Counter
from pathlib import Path

from PIL import Image, ImageStat

from group_templates import (
    BASE, DECODE, RESTORED, WORK, assert_open, digest, editor, library_of, sync_playwright, tempdir,
)

REFERENCE = WORK / "output/video-check/workshop"
FILM = {
    # Camera and aim in the viewer's XZY coordinate system (centimetres).
    16: {"film2": ([5370, 445, -80], [0, 1130, 95], 36),
         "film6": ([5250, 475, 1210], [0, 1155, 110], 37)},
    15: {"film2": ([-8870, 1870, -810], [-45, 930, -18], 44)},
    13: {"film34": ([-7280, 3450, -460], [4, 1460, 0], 44)},
    12: {"film92": ([-2040, -1240, 250], [0, -905, 0], 52)},
    11: {"film128": ([-9650, 3180, -110], [73, -240, -108], 37)},
    10: {"film128": ([-9690, 5110, -85], [-160, 1770, -85], 37)},
    8: {"film8": ([3850, -3670, 10500], [0, -260, 0], 41)},
    6: {"film8": ([3850, -3670, 10500], [0, 230, 0], 41)},
    3: {"film74": ([-11600, 5040, 250], [-40, 2710, 24], 39)},
    2: {"film66": ([-170, 530, 1280], [55, -120, 13], 52)},
    1: {"film61": ([-1850, 785, 960], [-56, -125, -12], 44),
        "film94": ([58, -410, -25], [690, -105, -340], 60)},
}


def framing(index, skins):
    for name, (eye, target, fov) in FILM[index].items():
        aspect, near, far = 16/9, .5, 250000
        f = 1 / math.tan(math.radians(fov/2))
        p = [f/aspect, 0, 0, 0, 0, f, 0, 0, 0, 0, -(far+near)/(far-near), -1,
             0, 0, -2*near*far/(far-near), 0]
        yield name, dict(eye=eye, target=target, fov=fov, aspect=aspect, clip=[near, far], zoom=1,
                         up=[0, 1, 0], projection=p, type="PerspectiveCamera", skins=skins,
                         file=None, sha256=None, filmSecond=int(name[4:]))


QUICK = {
    1: ["iso"], 2: ["iso"], 3: ["xm"], 4: ["iso", "walkway"], 6: ["iso"],
    12: ["iso"], 13: ["xm"], 15: ["xm"], 16: ["xp"],
}
STYLE = """
body #stage{position:fixed!important;top:55px;left:210px;width:1440px!important;height:1000px!important;z-index:10}
body #stage>*:not(canvas){visibility:hidden!important}#world{width:100%!important;height:100%!important}
"""

# Restore the actual camera, including old orthographic extents. Calling
# frameView alone would fit the current geometry and move the camera on copies.
POSE = """([shot,r])=>{
 const v=arkAssets.testView
 v.frameView(shot==='top'||shot==='front'?shot:'iso')
 const c=v.cam,p=r.projection
 if(c.type!==r.type)throw Error('Unexpected camera '+c.type)
 c.up.fromArray(r.up); c.position.fromArray(r.eye); v.controls.target.fromArray(r.target)
 c.near=r.clip[0];c.far=r.clip[1];c.zoom=r.zoom
 if(c.isPerspectiveCamera){c.aspect=r.aspect;c.fov=r.fov}
 else{
  const dx=r.zoom/p[0],dy=r.zoom/p[5],cx=-p[12]/p[0],cy=-p[13]/p[5]
  c.left=cx-dx;c.right=cx+dx;c.top=cy+dy;c.bottom=cy-dy
 }
 c.updateProjectionMatrix();c.lookAt(v.controls.target);v.controls.update();v.draw(true)
}"""

STATE = """()=>{
 const v=arkAssets.testView,c=v.cam,fx=v.appearances?.fx
 const keys=['map','normalMap','aoMap','roughnessMap','metalnessMap','emissiveMap','alphaMap']
 const counts=()=>Object.fromEntries(keys.map(k=>[k,0]))
 const materials={...counts(),slots:0,instances:0,alphaHash:0,glass:0,missingImages:0,
                  skin:counts(),distinctTextures:{},dimensions:{}}
 const ids=Object.fromEntries(keys.map(k=>[k,new Set()])),colors={},dyes={}
 const add=(hist,k,n)=>hist[k]=(hist[k]||0)+n
 let skins=0,dyed=0,rendered=0
 for(const row of v.rows){
  if(!row)continue
  rendered++
  const skin=row.p.startsWith('@skin/')
  if(skin)skins++
  if(row.e.colors?.some(Boolean)){dyed++;add(dyes,row.e.colors.join('/'),1)}
  const o=row.o
  if(row.j!==0||!o.visible)continue
  const list=Array.isArray(o.material)?o.material:[o.material]
  const slots=Array.isArray(o.material)?new Set(o.geometry.groups.filter(g=>g.count).map(g=>g.materialIndex)):[0]
  for(const slot of slots){
   const m=list[slot],n=o.count
   if(!m?.visible||!m.opacity)continue
   materials.slots++;materials.instances+=n
   if(m.alphaHash)materials.alphaHash+=n
   if(m.userData.glass)materials.glass+=n
   if(m.color)add(colors,'#'+m.color.getHexString(),n)
   for(const k of keys){
    const t=m[k]
    if(!t)continue
    materials[k]+=n
    if(skin)materials.skin[k]+=n
    if(ids[k].has(t))continue
    ids[k].add(t)
    const im=t.image
    if(!im?.width||!im?.height)materials.missingImages++
    else add(materials.dimensions,k+' '+im.width+'x'+im.height,1)
   }
  }
 }
 for(const k of keys)materials.distinctTextures[k]=ids[k].size
 const particles={emitters:fx?.emitters||0,lamps:fx?.lamps.length||0,lights:0,activeLights:0,
                  visible:0,instances:0,visibleInstances:0,spawnRadius:[]}
 for(const o of fx?.group.children||[]){
  if(o.userData.lamp){particles.lights++;if(o.visible&&o.intensity>0)particles.activeLights++}
  if(!o.userData.timer)continue
  particles.spawnRadius.push(o.userData.spawnRadius?.toArray()||null)
  particles.instances+=o.geometry.instanceCount
  if(o.visible){particles.visible++;particles.visibleInstances+=o.geometry.instanceCount}
 }
 return {eye:c.position.toArray(),target:v.controls.target.toArray(),up:c.up.toArray(),type:c.type,
  fov:c.fov??null,projection:c.projectionMatrix.toArray(),zoom:c.zoom,clip:[c.near,c.far],aspect:v.aspect,
  rendered,skins,materials,colors,dyes,dyed,particles,pending:v.surfaces.pending,failures:v.surfaces.failures,
  skinFailures:v.appearances?.failures||0,lighting:v.surfaces.preset,scale:v.motion?.scale??1}
}"""


def read(path):
    return json.loads(path.read_bytes())


def references():
    rows = {}
    for file in ("cameras.json", "cameras-x.json"):
        doc = read(REFERENCE / file)
        if doc["size"] != [1440, 1000]:
            raise ValueError(f"Unexpected reference resolution in {file}")
        for sample in doc["samples"]:
            row = rows.setdefault(sample["native"], {**sample, "shots": {}})
            if row["index"] != sample["index"] or row["n"] != sample["n"]:
                raise ValueError(sample["title"])
            row["shots"].update(sample["shots"])
    if sum(len(r["shots"]) for r in rows.values()) != 77:
        raise ValueError("Incomplete camera inventory")
    return rows


def jobs(quick, windmill, scratch, framing_only=False):
    refs = references()
    originals = read(BASE / "index.json")["items"]
    restored = read(RESTORED / "index.json")["items"]
    todo = [(BASE, i, i["native"]) for i in originals]
    todo.extend((RESTORED, i, i["from"]["original"]) for i in restored)
    if windmill:
        key = digest(windmill)
        source = next(k for k, r in refs.items() if r["index"] == 16)
        if key == source:
            raise ValueError("--windmill is the original")
        shutil.copyfile(windmill, scratch / (key + ".template"))
        subprocess.run(["node", "--input-type=module", "-e", DECODE, str(scratch), key], cwd=WORK, check=True)
        t = read(scratch / (key + ".json"))
        item = dict(native=key, title=t["name"], creator=t["creator"], n=len(t["entries"]))
        todo.append((scratch, item, source))
    if framing_only:
        todo = sorted((job for job in todo if refs[job[2]]["index"] in FILM),
                      key=lambda job: -refs[job[2]]["index"])
    for folder, item, base in todo:
        ref = refs[base]
        shots = QUICK.get(ref["index"], []) if quick else list(ref["shots"])
        if not shots:
            continue
        if ref["n"] != item["n"] or digest(folder / (item["native"] + ".template")) != item["native"]:
            raise ValueError(f"Template mismatch {item['title']}")
        record = dict(index=ref["index"], title=item["title"], n=item["n"], creator=item["creator"],
                      base=base, native=item["native"], copy=item["native"] != base, shots={})
        views = (dict(framing(ref["index"], ref["shots"]["iso"]["skins"])) if framing_only
                 else {shot: ref["shots"][shot] for shot in shots})
        yield folder, item, record, views


def camera_delta(rec, ref):
    if rec["type"] != ref["type"] or rec["fov"] != ref["fov"]:
        raise ValueError("Camera type or field of view changed")
    delta = {k: max(abs(a-b) for a, b in zip(rec[k], ref[k], strict=True))
             for k in ("eye", "target", "up", "projection", "clip")}
    delta.update({k: abs(rec[k]-ref[k]) for k in ("aspect", "zoom")})
    if any(v > (1e-3 if k in ("eye", "target") else 1e-8) for k, v in delta.items()):
        raise ValueError(f"Camera mismatch {delta}")
    return delta


def take(page, dest, record, shot, ref, size):
    stem = record["base"][:10] + "-" + shot
    path = dest / (stem + ("-new" if record["copy"] else "") + ".jpg")
    page.evaluate(POSE, [shot, ref])
    page.wait_for_timeout(235)
    rec = page.evaluate(STATE)
    rec["cameraDelta"] = camera_delta(rec, ref)
    rec["reference"] = ref["file"]
    rec["referenceSha256"] = ref["sha256"]
    if "filmSecond" in ref:
        rec["filmSecond"] = ref["filmSecond"]
    rec["skinDelta"] = rec["skins"] - ref["skins"]
    if rec["rendered"] != record["n"] or rec["scale"] != 1:
        raise ValueError(f"Unexpected render count or scale {rec['rendered']} {rec['scale']}")
    page.locator("#world").screenshot(path=path, type="jpeg", quality=96, timeout=22000)
    with Image.open(path) as im:
        if im.size != tuple(size) or max(ImageStat.Stat(im).stddev) <= 8:
            raise ValueError(f"Invalid screenshot {path}")
    return dict(rec, file=path.name, sha256=digest(path))


def run(exe, dest, quick, windmill, framing_only=False):
    if dest in (REFERENCE.resolve(), BASE.resolve(), RESTORED.resolve()):
        raise ValueError("Choose a separate destination")
    dest.mkdir(parents=True, exist_ok=True)
    if framing_only and (dest / "summary.json").exists() and not read(dest / "summary.json").get("framingOnly"):
        raise ValueError("Use a separate --dest for --framing-only")
    size = [1600, 900] if framing_only else [1440, 1000]
    doc = dict(library=library_of(exe.parent).name, unit="cm", axes="WebView world XYZ = game XZY",
               size=size, quick=quick, samples=[], complete=False,
               counts="Materials and colors count material slots times placed instances. Textures are distinct per map type.")
    if framing_only:
        doc.update(framingOnly=True, reference="Estimated framing by video time. Camera deltas compare to the fitted pose only.")
    totals = Counter()

    def save():
        doc["totals"] = dict(totals)
        tmp = dest / "summary.json.tmp"
        tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(dest / "summary.json")

    with tempdir() as tmp, sync_playwright() as pw:
        todo = list(jobs(quick, windmill, Path(tmp), framing_only))
        doc["expected"] = sum(len(shots) for _, _, _, shots in todo)
        with editor(pw, Path(tmp) / "profile", "--empty", exe=exe) as (_, page, issues):
            page.set_viewport_size(dict(width=1880, height=1160))
            page.locator("#grid").click()
            page.add_style_tag(content=STYLE.replace("1440px", f"{size[0]}px").replace("1000px", f"{size[1]}px"))
            for folder, item, record, views in todo:
                doc["samples"].append(record)
                try:
                    page.locator("#open").click()
                    page.locator("#skImport").check()
                    page.locator("#file").set_input_files(folder / (item["native"] + ".template"))
                    page.locator("#dialog").wait_for(state="hidden", timeout=45000)
                    page.mouse.move(10, 48)
                    assert_open(page, folder, item, issues)
                    for shot, ref in views.items():
                        rec = take(page, dest, record, shot, ref, size)
                        record["shots"][shot] = rec
                        totals["shots"] += 1
                        totals["copies" if record["copy"] else "originals"] += 1
                        for name in ("pending", "failures", "skinFailures"):
                            totals[name] += rec[name]
                        totals["missingImages"] += rec["materials"]["missingImages"]
                    assert_open(page, folder, item, issues)
                    print(totals["shots"], "/", doc["expected"], record["title"], flush=True)
                except Exception as exc:
                    record["error"] = str(exc)[:500]
                    record["issues"] = issues[:5]
                    if not page.is_closed():
                        record["world"] = page.locator("#world").evaluate("o=>({...o.dataset})", timeout=3000)
                    raise
                finally:
                    save()
    doc["complete"] = totals["shots"] == doc["expected"]
    save()
    print(dict(totals), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True, type=Path)
    parser.add_argument("--dest", required=True, type=Path)
    parser.add_argument("--windmill", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--quick", action="store_true")
    mode.add_argument("--framing-only", action="store_true", help="Estimate 16:9 framing from the matched clips")
    args = parser.parse_args()
    run(args.exe.resolve(), args.dest.resolve(), args.quick, args.windmill, args.framing_only)
