import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {audit} from './audit.js';

const dir = path.dirname(fileURLToPath(import.meta.url));
const catalog = JSON.parse(fs.readFileSync(path.join(dir, 'catalog.json')));
const floor = Object.keys(catalog.classes).find(k => k.endsWith('.Floor_Metal_C'));
const piece = (x, yaw=0) => ({structure:floor,loc:{x, y:0, z:0}, rot:{pitch:0, yaw, roll:0}});
const run = async entries => {
  let step = -1;
  const rows = await audit(catalog, entries, (done, total) => {
    assert.equal(total, entries.length);
    assert.ok(done >= step && done <= total);
    step = done;
  });
  assert.equal(step, entries.length);
  assert.equal(rows.length, entries.length);
  rows.forEach((r, i) => {
    if (r.state === 'exact' || r.state === 'angle') {
      assert.ok(r.parent >= 0 && r.parent < entries.length && r.parent !== i && r.name.length);
    } else assert.ok(r.parent === -1 && r.name === '');
  });
  return rows;
};
assert.deepEqual(await run([]), []);
assert.deepEqual((await run([piece(0)])).map(x=>x.state), ['none']);
assert.deepEqual((await run([piece(-300),piece(0)])).map(x=>x.state), ['exact','exact']);
assert.deepEqual((await run([piece(0),piece(300,90)])).map(x=>x.state), ['angle','angle']);
assert.equal((await run([piece(0),piece(301)]))[0].state, 'exact');
assert.equal((await run([piece(0),piece(301.01)]))[0].state, 'none');
assert.equal((await run([piece(0),piece(300,0.25)]))[1].state, 'angle');
assert.equal((await run([piece(0),piece(300,359.9)]))[1].state, 'exact');
assert.equal((await run([{structure:'absent',loc:piece(0).loc}]))[0].state, 'unknown');
assert.ok((await run(Array(50001).fill(piece(0)))).every(r=>r.state==='unknown'));
const expected = {
  '1459-building-0':[1622,12,1,0],
  '2054-building-0':[390,0,0,0],
  '405-building-0':[272,0,0,0],
  '452-building-0':[1980,1,6,0],
  '452-building-1':[12,0,0,0]
};
for (const [id, baseline] of Object.entries(expected)) {
  const input = path.join(dir, '..', 'template-'+id+'.json');
  if (!fs.existsSync(input)) continue;
  const entries = JSON.parse(fs.readFileSync(input)).entries;
  for (const e of entries) {
    const data = catalog.classes[e.structure];
    assert.ok(data.item && data.itemZh && data.zh && data.mesh && data.base && data.flags);
    assert.ok(catalog.snaps[data.snaps].length);
  }
  const rows = await run(entries);
  const counts = ['exact','angle','none','unknown'].map(s=>rows.filter(x=>x.state===s).length);
  assert.deepEqual(counts, baseline);
  console.log(id, counts);
}
console.log('Audit checks passed');
