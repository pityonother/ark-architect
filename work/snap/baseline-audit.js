import { solve } from './solve.js';

// A local geometry check, not a construction-order or server placement simulation.
// Candidates beyond 500 UE are deliberately out of scope, just as in test.mjs.
const RANGE = 500;
const MAX_ENTRIES = 50000;
const MAX_CELL_LOAD = 256;
const MAX_PARENT_CHECKS = 256;
const MAX_SOLVES = 2000000;
const unknown = () => ({state: 'unknown', parent: -1, name: ''});
const closeAngle = (a, b) => Math.abs(((a - (b ?? 0)) % 360 + 540) % 360 - 180) < 0.25;
const grid = x => Math.floor(x / RANGE);
const key = (x,y,z) => x + ',' + y + ',' + z;
const squared = (a,b) => (a.x-b.x)**2 + (a.y-b.y)**2 + (a.z-b.z)**2;
const canUse = e => e?.loc && [e.loc.x, e.loc.y, e.loc.z].every(Number.isFinite) &&
    ['pitch','yaw','roll'].every(k => Number.isFinite(e.rot?.[k] ?? 0));
const pause = () => globalThis.scheduler?.yield?.() ?? new Promise(res => setTimeout(res, 1));

export async function audit(catalog, entries, progress = () => {}) {
  const n = entries.length, result = new Array(n);
  progress(0, n);
  // Avoid unbounded allocation of spatial buckets on malformed or giant imports.
  // A truncated search is never reported as evidence of missing support.
  if (n > MAX_ENTRIES) {
    for (let i = 0; i < n; i++) {
      result[i] = unknown();
      if ((i+1) % 8192 === 0) { progress(i+1,n); await pause(); }
    }
    progress(n,n);
    return result;
  }
  const cells = new Map(), supported = new Uint8Array(n);
  let nextYield = performance.now() + 8;
  for (let i = 0; i < n; i++) {
    const e = entries[i];
    if (canUse(e)) {
      const {x,y,z} = e.loc;
      const k = key(grid(x),grid(y),grid(z));
      const bucket = cells.get(k);
      if (!bucket) cells.set(k, [i]);
      else if (bucket.length <= MAX_CELL_LOAD) bucket.push(i);
      const cls = catalog.classes[e.structure];
      if (cls && catalog.snaps[cls.snaps]?.length) supported[i] = 1;
    }
    if (performance.now() >= nextYield) {
      await pause();
      nextYield = performance.now() + 8;
    }
  }
  let checks = 0;
  for (let i = 0; i < n; i++) {
    const e = entries[i];
    result[i] = unknown();
    if (supported[i] && checks < MAX_SOLVES) {
      const x = grid(e.loc.x), y = grid(e.loc.y), z = grid(e.loc.z);
      const near = [];
      let truncated = false;
      for (let dx=-1; dx<=1; dx++) for (let dy=-1; dy<=1; dy++) for (let dz=-1; dz<=1; dz++) {
        const bucket = cells.get(key(x+dx,y+dy,z+dz));
        if (!bucket) continue;
        if (bucket.length > MAX_CELL_LOAD) truncated = true;
        for (const j of bucket) {
          if (j === i) continue;
          const d = squared(entries[j].loc, e.loc);
          if (d < RANGE * RANGE) {
            if (!supported[j]) truncated = true;
            else near.push({j,d});
          }
        }
      }
      near.sort((a,b) => a.d-b.d || a.j-b.j);
      if (near.length > MAX_PARENT_CHECKS) truncated = true;
      let hit;
      for (let j = 0; j < Math.min(near.length,MAX_PARENT_CHECKS); j++) {
        if (checks >= MAX_SOLVES) { truncated = true; break; }
        checks++;
        const parent = near[j].j;
        for (const opt of solve(catalog, entries[parent], e.structure, e.loc, e.rot?.yaw ?? 0)) {
          if (squared(opt.loc, e.loc) > 1) continue;
          const exact = ['yaw','pitch','roll'].every(k => closeAngle(opt.rot[k], e.rot?.[k]));
          if (!hit || exact) hit = {state: exact ? 'exact' : 'angle', parent, name: opt.name};
          if (exact) break;
        }
        if (hit?.state === 'exact') break;
        if (performance.now() >= nextYield) {
          progress(i,n);
          await pause();
          nextYield = performance.now() + 8;
        }
      }
      if (hit) result[i] = hit;
      else if (!truncated) result[i].state = 'none';
    }
    if (performance.now() >= nextYield) {
      progress(i+1,n);
      await pause();
      nextYield = performance.now() + 8;
    }
  }
  progress(n,n);
  return result;
}
