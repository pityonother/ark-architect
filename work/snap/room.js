import { solve } from './solve.js';
import { makeEntry, newTemplate } from '../exchange/exchange.js';

const TIERS = new Set(['泰克', '金属', '石制', '木制']);
const EPS = 0.01;

function dimension(input, max, label) {
  const value = Number(input);
  if (!Number.isInteger(value) || value < 1 || value > max) {
    throw new RangeError(label + '必须是 1 到 ' + max + ' 之间的整数');
  }
  return value;
}

/** Construct a centered, single-room structure in native UE coordinates.
 * Desired locations select actual socket matches. Only the initial foundation
 * gets a free transform. +Y is the front face in the editor's front view.
 */
export function room(catalog, options = {}) {
  const { tier = '泰克', glass = true, roof = true } = options;
  const width = dimension(options.width ?? 3, 20, '宽度');
  const depth = dimension(options.depth ?? 3, 20, '进深');
  const height = dimension(options.height ?? 2, 6, '墙高');
  if (!TIERS.has(tier)) throw new RangeError('请选择泰克、金属、石制或木制');

  // The scaffolding and hidden door also advertise the plain Wall tag.
  // Resolve only material-matched vanilla building parts with actual sockets.
  const keys = Object.keys(catalog.classes);
  function find(tag, material = tier) {
    const candidates = keys.filter(k => {
      const c = catalog.classes[k];
      return k.startsWith('/Game/PrimalEarth/') && c.tag === tag &&
        c.material === material && c.item && c.mesh && catalog.snaps[c.snaps]?.length &&
        !k.includes('/SecretDoorways/');
    });
    if (candidates.length !== 1) throw new Error('无法唯一确定建筑件 ' + material + ' ' + tag);
    return candidates[0];
  }
  const floor = find('Floor_Square'), wall = find('Wall');
  const frame = find('Wall_Doorway_Short'), door = find('Door_Short');
  const glassWall = glass && find('Wall', '温室'), cap = roof && find('Ceiling_Square');
  const t = newTemplate(width + '×' + depth + ' ' + tier + (glass ? '玻璃屋' : '小屋'));
  t.description = width + '×' + depth + ' 格，' + height + ' 墙高，' +
    (roof ? '平顶' : '露天') + '。入口位于正面，建议在平地试建。';

  // Derive the tile spacing and foundation top from the selected tier's DevKit data.
  const sockets = key => catalog.snaps[catalog.classes[key].snaps];
  const side = sockets(floor).find(s => s.to && s.name === 'TO Front Middle');
  const upper = sockets(wall).find(s => s.to && s.name === 'TO Top Middle');
  if (!side || !upper || side.p[0] <= 0 || upper.p[2] <= 0) throw new Error('缺少标准地基或墙体吸附点');
  const step = side.p[0] * 2, rise = upper.p[2] * 2, baseZ = side.p[2];
  const X = i => (i - (width-1)/2) * step;
  const Y = j => (j - (depth-1)/2) * step;
  function attach(parent, key, at, yaw) {
    const best = solve(catalog, parent, key, at, yaw ?? parent.rot.yaw).find(v =>
      Math.hypot(v.loc.x-at.x, v.loc.y-at.y, v.loc.z-at.z) < EPS &&
      (yaw == null || Math.abs(((v.rot.yaw - yaw) % 360 + 540) % 360 - 180) < EPS));
    if (!best) throw new Error('没有可用的真实吸附点放置' + catalog.classes[key].zh);
    const entry = makeEntry(key, best.loc, best.rot);
    t.entries.push(entry);
    return entry;
  }

  // Grow foundations from a central tile so the first placed part is near the origin.
  const midX = Math.floor((width-1)/2), midY = Math.floor((depth-1)/2);
  const grid = Array.from({length: depth}, () => Array(width));
  const cells = [];
  for (let j=0; j<depth; j++) for (let i=0; i<width; i++) {
    cells.push({i,j, distance:Math.abs(i-midX)+Math.abs(j-midY)});
  }
  cells.sort((a,b) => a.distance-b.distance);
  for (const {i,j,distance} of cells) {
    const at = {x:X(i),y:Y(j),z:0};
    if (!distance) {
      const root = makeEntry(floor,at);
      t.entries.push(root);
      grid[j][i] = root;
    } else {
      const parent = i !== midX ? grid[j][i+Math.sign(midX-i)] : grid[j+Math.sign(midY-j)][i];
      grid[j][i] = attach(parent, floor, at, 0);
    }
  }

  // One socket per boundary edge. Corners have two perpendicular wall slots.
  const edges = [];
  function edge(i,j,dx,dy,yaw,entrance=false) {
    edges.push({i,j, x:X(i)+dx*step/2, y:Y(j)+dy*step/2,
      yaw, entrance, parent:grid[j][i]});
  }
  for (let i=0; i<width; i++) {
    edge(i,depth-1,0,1,90,i===midX);
    edge(i,0,0,-1,-90);
  }
  for (let j=0; j<depth; j++) {
    edge(width-1,j,1,0,0);
    edge(0,j,-1,0,-180);
  }
  for (let level=0; level<height; level++) for (const side of edges) {
    const entry = level === 0 && side.entrance;
    const window = glass && (level > 0 || (height === 1 && side.yaw !== 90));
    const key = entry ? frame : window ? glassWall : wall;
    const at = {x:side.x, y:side.y, z:baseZ+(level+0.5)*rise};
    side.parent = attach(side.parent, key, at, side.yaw);
    if (entry) attach(side.parent, door, side.parent.loc, side.yaw);
  }

  if (roof) {
    // Build the perimeter first and move in one ring at a time. This keeps
    // construction adjacent to existing supports without inventing structural rules.
    const top = Array.from({length:depth}, () => Array(width));
    const z = baseZ + height*rise;
    // Start at the +X walls. Extend along both end walls, then close the
    // perimeter. Keeping every roof panel at zero yaw aligns panel seams.
    const tile = (i,j,parent) => {
      if (!top[j][i]) top[j][i] = attach(parent,cap,{x:X(i),y:Y(j),z},0);
    };
    for (const {i,j,parent,yaw} of edges) if (yaw === 0) tile(i,j,parent);
    for (const j of [0,depth-1]) {
      for (let i=width-2; i>=0; i--) tile(i,j,top[j][i+1]);
    }
    for (let j=1; j<depth-1; j++) tile(0,j,top[j-1][0]);
    const ring = (i,j) => Math.min(i,j,width-1-i,depth-1-j);
    cells.sort((a,b) => ring(a.i,a.j)-ring(b.i,b.j));
    for (const {i,j} of cells) {
      if (top[j][i]) continue;
      const parent = top[j][i-1] || top[j][i+1] || top[j-1][i] || top[j+1][i];
      tile(i,j,parent);
    }
  }
  return t;
}
