// Run from the repository root: node --test work/exchange/writer.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync, readFileSync, readdirSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {join} from 'node:path';
import {inflateSync} from 'node:zlib';
import {buildSync} from 'esbuild';
import {encodeGroupNative} from '../../tools/group_native.mjs';
import {makeEntry, newTemplate, parseTemplate, stringifyTemplate} from './exchange.js';
import {parseBinary} from './native.js';
import {encodeNative} from './writer.js';

const root = fileURLToPath(new URL('../../', import.meta.url));
const payload = bytes => inflateSync(bytes.subarray(8));
const samples = join(root,'local-data/collections/changqing');
const wind = '风车—1';

function fixture() {
  const t = newTemplate('风车 🏡 · \uFEFF\uf0ff');
  t.creator = '\uFEFF作者';
  const e = makeEntry('/Game/Test/Wall.Wall_C',
    {x: -0, y: 1/3, z: -1.525}, {roll: -90, yaw: 178.24999999999997});
  e.bIsFlipped = true;
  e.skin = '/Mod/Structure/Glass.Glass_C';
  e.skinId = 0xffffffff;
  e.skinVariant = 115;
  e.skinData = {
    nameParams: ['N1', 'N2', '字'], stringParams: ['VRT^3','BSE^0|0|0|1.5',''],
    floatParams: [Math.fround(0.1), -0, -1, 0.5], objectParams: [],
  };
  e.colors = [0, 9, 107, 115, 108, 0];
  e.containerName = '仓库';
  t.entries.push(e, makeEntry(e.structure), structuredClone(e));
  t.snapOverrides = [2, 0];
  return t;
}

test('UTF-16, signed zero, skin IDs, BSE, dye slots and snap order survive browser-compatible export', () => {
  const t = fixture(), saved = structuredClone(t);
  const bytes = encodeNative(t);
  assert.equal(bytes.constructor, Uint8Array);
  assert.deepEqual(parseBinary(bytes), saved);
  assert.deepEqual(t, saved);
  assert.deepEqual(payload(bytes), payload(encodeGroupNative(t)));
  const bundle = buildSync({entryPoints: [join(root, 'work/exchange/writer.js')],
    bundle:true, platform:'browser', format:'esm', write:false});
  assert.ok(bundle.outputFiles[0].contents.length > 0);
});

test('handles repeated paths, buffer growth and the full 2,000-piece limit', () => {
  const t = fixture();
  t.description = '测'.repeat(32765);
  t.entries = Array.from({length:2000}, (_, i) => i % 2 ? t.entries[0] : t.entries[1]);
  t.snapOverrides = [0, 1999];
  assert.deepEqual(parseBinary(encodeNative(t)), t);
  t.entries.push(t.entries[1]);
  assert.throws(() => encodeNative(t), /2,000/);
  assert.throws(() => encodeNative(newTemplate()), /尚未放置/);
});

test('rejects extension fields, errors and lossy conversions without touching input', () => {
  for (const [change, issue] of [
    [t => t.extra = 12, /扩展字段/],
    [(_t,e) => e.loc.extra = true, /扩展字段/],
    [(_t,e) => e.skinData.extra = undefined, /扩展字段/],
    [(_t,e) => e.colors.extra = 0, /扩展字段/],
    [(_t,e) => delete e.skinData, /objectParams/],
    [(_t,e) => e.skinData.objectParams.push('/Mod/Unknown'), /对象引用/],
    [(_t,e) => e.skinData.stringParams = Array(4097).fill(''), /4096/],
    [(_t,e) => e.skinData.nameParams.push(0), /文本/],
    [(_t,e) => e.skinData.floatParams.push(0.1), /单精度/],
    [(_t,e) => e.skinData.floatParams.push(NaN), /单精度/],
    [(_t,e) => e.colors[2] = 0x80000000, /32 位整数/],
    [(_t,e) => e.colors[2] = -0, /回读/],
    [(_t,e) => e.colors = Array(257).fill(0), /256/],
    [(_t,e) => e.skinId = 2 ** 32, /皮肤 ID/],
    [(_t,e) => e.skinId = -1, /皮肤 ID/],
    [(_t,e) => e.skinVariant = 2 ** 31, /32 位整数/],
    [(_t,e) => e.rot.roll = Infinity, /非有限/],
    [t => t.snapOverrides = [3], /snapOverrides/],
    [t => t.creator = 'X\0Y', /空字符/],
    [t => t.description = '\ud800', /Unicode/],
    [t => t.description = 'x'.repeat(4 * 1024 * 1024), /4 MiB/],
  ]) {
    const t = fixture();
    change(t, t.entries[0]);
    const before = structuredClone(t);
    assert.throws(() => encodeNative(t), issue);
    assert.deepEqual(t, before);
  }
});

const installed = process.env.ARK_TEMPLATE_DIR ||
  'C:/Program Files (x86)/Steam/steamapps/common/ARK Survival Ascended/ShooterGame/Saved/StructureTemplates';
for (const [name, dir] of [['group originals',samples], ['restored copies',samples+'-restored'],
                           ['installed hammer files',installed]]) {
  test(name + ' retain the original UE payload and decoded fields', {skip:!existsSync(dir)}, ctx => {
    const files = readdirSync(dir).filter(k => /\.template$/i.test(k));
    let count = 0;
    for (const file of files) {
      const raw = readFileSync(join(dir,file));
      const t = parseBinary(raw);
      const bytes = encodeNative(t);
      assert.deepEqual(payload(bytes), payload(raw), file);
      assert.deepEqual(parseBinary(bytes), t, file);
      count += t.entries.length;
    }
    ctx.diagnostic(files.length + ' templates, ' + count + ' pieces');
  });
}

const manifest = join(samples,'index.json');
const reference = existsSync(manifest) && JSON.parse(readFileSync(manifest)).items.find(i => i.title === wind);
test('windmill JSON edits only change requested colors and keep the original intact', {skip:!reference}, () => {
  const filename = join(samples,reference.native+'.template');
  const original = readFileSync(filename);
  const t = parseTemplate(readFileSync(join(samples,reference.native+'.json'),'utf8'));
  const before = stringifyTemplate(t);
  assert.equal(before, stringifyTemplate(parseBinary(original)));
  const edited = structuredClone(t);
  edited.name += ' · 木色';
  for (const e of edited.entries) {
    if (e.skinId === 1375642) e.colors = [107, 9, 108, 0, 115, 0];
  }
  assert.ok(edited.entries.some((e,i) => e.colors.length && !t.entries[i].colors.length));
  const bytes = encodeNative(edited);
  assert.deepEqual(payload(bytes), payload(encodeGroupNative(edited)));
  assert.deepEqual(parseBinary(bytes), edited);
  assert.equal(stringifyTemplate(t), before);
  assert.deepEqual(readFileSync(filename), original);
});
