/**
 * Geometric snap suggestions for ASA's uncooked structure data.
 * All points, offsets and rotations are in UE coordinates, independent of the renderer.
 * The game still owns collision, terrain, support, script overrides and server rules.
 */
const D = Math.PI / 180;
const normalize = a => ((a % 360 + 540) % 360) - 180;
const clean = n => Math.abs(n) < 1e-9 ? 0 : n;
const intersects = (a, b) => (a & b) !== 0;

// HasStructureTags checks the opposite actor's primary and secondary FNames.
// The catalog contains ASCII names, including the serialized "None" sentinel.
// CheckAdditionalStructureTag can supply more names at runtime in the game.
function hasTag(actor, list) {
  if (!list?.length) return false;
  const primary = actor.tag?.toLowerCase();
  return list.some(value => {
    const tag = value?.toLowerCase();
    if (!tag || tag === 'none') return false;
    return tag === primary || actor.rules?.SecondaryStructureTags?.some(t => t?.toLowerCase() === tag);
  });
}

function matches(point, other, cls, side) {
  if (point.allow && !intersects(point.allow, other.flags)) return false;
  if (intersects(point.deny, other.flags)) return false;
  for (let i = 0; i < 3; i++) {
    const filter = point.extraAllow[i], flags = other.extra[i];
    if (filter && !intersects(filter, flags)) return false;
    if (intersects(point.extraDeny[i], flags)) return false;
  }
  const includes = point[side + 'IncludeTags'], excludes = point[side + 'ExcludeTags'];
  if (includes?.length && !hasTag(other,includes)) return false;
  if (excludes?.length && hasTag(other,excludes)) return false;
  const types = point[side + 'IncludeTypes'];
  const classMatches = list => list.includes(cls) || list.includes(other.base) ||
    other.ancestry?.some(t => list.includes(t));
  if (types?.length && !classMatches(types)) return false;
  const excluded = point[side + 'ExcludeTypes'];
  if (excluded?.length && classMatches(excluded)) return false;
  return true;
}

/** DevKit APrimalStructure::AllowSnapByTypeFlags checks TO without a peer
 * index before it evaluates FROM in the context of the TO socket. These
 * checks are directional. A zero TO primary mask never permits attaching.
 */
export function compatible(target, targetClass, a, source, sourceClass, b) {
  if (!a?.to || !b?.from || !a.allow || !intersects(b.group,a.group)) return false;
  for (let i=0; i<3; ++i) {
    if (b.extraGroup[i] && !intersects(b.extraGroup[i],a.extraGroup[i])) return false;
  }
  return matches(a,source,sourceClass,'to') && matches(b,target,targetClass,'from');
}

// UE FRotator uses positive pitch towards +Z and positive yaw towards +Y.
function matrix({pitch = 0, yaw = 0, roll = 0}) {
  const sp = Math.sin(pitch * D), cp = Math.cos(pitch * D);
  const sy = Math.sin(yaw * D), cy = Math.cos(yaw * D);
  const sr = Math.sin(roll * D), cr = Math.cos(roll * D);
  return [cp*cy, sr*sp*cy-cr*sy, -cr*sp*cy-sr*sy,
          cp*sy, sr*sp*sy+cr*cy, -cr*sp*sy+sr*cy,
          sp, -sr*cp, cr*cp];
}

function transform(m, [x,y,z]) {
  return [m[0]*x + m[1]*y + m[2]*z, m[3]*x + m[4]*y + m[5]*z, m[6]*x + m[7]*y + m[8]*z];
}

function combine(a, b) {
  const m = [], p = matrix({pitch:b[0], yaw:b[1], roll:b[2]});
  for (let i = 0; i < 3; i++) {
    const col = transform(a, [p[i], p[i+3], p[i+6]]);
    m[i] = col[0]; m[i+3] = col[1]; m[i+6] = col[2];
  }
  return m;
}

function getRotation(m) {
  const cp = Math.hypot(m[0],m[3]);
  return {
    pitch: clean(Math.atan2(m[6], cp) / D),
    yaw: clean(normalize((cp < 1e-8 ? Math.atan2(-m[1],m[4]) : Math.atan2(m[3],m[0])) / D)),
    roll: cp < 1e-8 ? 0 : clean(normalize(Math.atan2(-m[7], m[8]) / D)),
  };
}

const terms = {Front:'前',Back:'后',Top:'上',Bottom:'下',Bot:'下',Left:'左',Right:'右',
  Middle:'中',Center:'中心',Pillar:'柱',Corner:'角',MiddleTri:'三角',Tri:'三角',Square:'方形',
  Gateway:'大门',Door:'门',Doorway:'门框',Window:'窗',Ladder:'梯子',Railing:'栏杆',
  Half:'半格',Up:'升',Down:'降',UP:'升',DOWN:'降',In:'内',Out:'外',Rev:'反向',
  Slope:'斜坡',Slopes:'斜坡',Shallow:'缓坡',Flat:'扁平',Ramp:'坡道'};
function label(name) {
  return name.replace(/^(?:TO|FROM)\s+/i, '').replace(/\b\w+\b/g, w => terms[w] || w)
    .replace(/([\u4e00-\u9fff]) (?=[\u4e00-\u9fff])/g, '$1');
}

export function solve(catalog, targetEntry, sourceStructure, cursor = targetEntry?.loc, preferredYaw = 0) {
  const targetClass = targetEntry?.structure;
  const target = catalog?.classes?.[targetClass], source = catalog?.classes?.[sourceStructure];
  if (!target?.snaps || !source?.snaps || !targetEntry.loc) return [];
  const tos = catalog.snaps[target.snaps], froms = catalog.snaps[source.snaps];
  if (!tos?.length || !froms?.length) return [];
  const loc0 = targetEntry.loc, base = matrix(targetEntry.rot || {});
  // Floors and ceilings opt out of attachment-point rotation, with explicit exceptions
  // for triangular tiles. Do not rotate an already aligned lateral offset a second time.
  const rotate = source.rotate !== false || hasTag(target,source.rotateTags);
  const candidates = new Map();
  for (let to = 0; to < tos.length; to++) {
    const a = tos[to];
    if (!a.to) continue;
    const [px, py, pz] = transform(base, a.p);
    const point = {x:clean(loc0.x+px), y:clean(loc0.y+py), z:clean(loc0.z+pz)};
    const distance = Math.hypot(point.x - cursor.x, point.y - cursor.y, point.z - cursor.z);
    const oriented = rotate ? combine(base, a.r) : base;
    for (let from = 0; from < froms.length; from++) {
      const b = froms[from];
      if (!compatible(target,targetClass,a,source,sourceStructure,b)) continue;
      const m = combine(oriented, b.r), rot = getRotation(m);
      const [x,y,z] = transform(m, b.p);
      const loc = {x:clean(point.x-x), y:clean(point.y-y), z:clean(point.z-z)};
      // Only quantize the identity used for merging equivalent sockets, never the result.
      const key = [loc.x,loc.y,loc.z,...m].map(v => Math.round(v*1e4)).join('_');
      const old = candidates.get(key);
      if (old && old.distance <= distance) continue;
      const angle = Math.abs(normalize(rot.yaw - preferredYaw));
      const name = label(a.name) + ' · ' + label(b.name);
      const lift = /^(?:FROM )?(?:UP|DOWN)\b/i.test(b.name) ? Math.abs(loc.z - loc0.z) : 0;
      candidates.set(key, {distance,angle,lift, result:{loc, rot, name, from, to, point}});
    }
  }
  return [...candidates.values()].sort((a,b) =>
    Math.round((a.distance - b.distance) * 10000) ||
    Math.round((a.angle - b.angle) * 10000) ||
    a.lift - b.lift || a.result.to - b.result.to || a.result.from - b.result.from
  ).map(c => c.result);
}
