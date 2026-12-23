import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync, readdirSync, existsSync} from 'node:fs';
import {join} from 'node:path';
import {deflateSync, inflateSync} from 'node:zlib';
import {parseBinary} from './native.js';
import {parseTemplate, stringifyTemplate} from './exchange.js';

const dir = process.env.ARK_TEMPLATE_DIR ||
  'C:/Program Files (x86)/Steam/steamapps/common/ARK Survival Ascended/ShooterGame/Saved/StructureTemplates';
const gtp = join(dir, 'GTP HQ 3.0 Functional and Efficient.template');
const reference = new URL('../template-452-building-0.json', import.meta.url);
const noGtp = !existsSync(gtp);

// One synthetic entry. The three array slots are in the order observed
// in UE 5.8.3. No user template or game asset is needed by these tests.
function skinFixture({floats = [0, 0], names = [], strings = [], count = floats.length} = {}) {
  const i32 = n => { const b = Buffer.alloc(4); b.writeInt32LE(n); return b; };
  const f32 = n => { const b = Buffer.alloc(4); b.writeFloatLE(n); return b; };
  const text = s => Buffer.concat([i32(-1-s.length), Buffer.from(s+'\0', 'utf16le')]);
  const list = a => Buffer.concat([i32(a.length), ...a.map(text)]);
  const raw = Buffer.concat([
    i32(1), text('Editor'), text('Sample'), i32(0), i32(0), i32(0),
    list(['/Game/Tests/Piece.Piece_C', '/Game/Tests/Skin.Skin_C']), i32(1),
    Buffer.from([0,0,1,0]), Buffer.alloc(48), i32(0), text('None'),
    i32(12), i32(0), i32(3), i32(count), ...floats.map(f32), list(names), list(strings),
    i32(2), i32(47), i32(3), text('Storage'), text('tail'),
  ]);
  // Use only literal bytes and escapes, independent of the game's zero-run encoder.
  const packed = Buffer.from([...raw].flatMap(b => b < 240 ? [b] : [240, b]));
  return Buffer.concat([i32(1), i32(packed.length), deflateSync(packed)]);
}

test('native skin arrays include zero values, floats, names and strings without shifting later fields', () => {
  for (const spec of [
    {floats:[0, 0], names:[], strings:[]},
    {floats:[0.1, -1.25, 0, 3.75], names:['A', '标记'], strings:['', '次', 'note']},
    {floats:[], names:['N1', 'N2'], strings:[]},
  ]) {
    const [e] = parseBinary(skinFixture(spec)).entries;
    assert.deepEqual(e.skinData, {floatParams:spec.floats.map(Math.fround), nameParams:spec.names,
      stringParams:spec.strings, objectParams:[]});
    assert.equal(e.skinVariant, 3);
    assert.equal(e.skinId, 12);
    assert.deepEqual(e.colors, [47,3]);
    assert.equal(e.containerName, 'Storage');
    assert.equal(e.miscEntryData, 'tail');
  }
});

test('native skin data rejects unsafe lengths and non-finite values', () => {
  for (const count of [-1,4097]) assert.throws(() => parseBinary(skinFixture({count})), /列表长度/);
  for (const value of [NaN, Infinity, -Infinity]) {
    assert.throws(() => parseBinary(skinFixture({floats:[value]})), /非有限/);
  }
});

test('read-only GTP HQ import reproduces the 1,987-piece Wikily 452/0 JSON byte for byte',
  {skip:noGtp || !existsSync(reference)}, () => {
    const original = readFileSync(gtp);
    const bytes = new Uint8Array(original.length+5);
    bytes.set(original, 3);
    const t = parseBinary(bytes.subarray(3, 3 + original.length));
    assert.equal(t.entries.length, 1987);
    assert.equal(stringifyTemplate(t), readFileSync(reference, 'utf8'));
    assert.deepEqual(Buffer.from(bytes.subarray(3, 3 + original.length)), original);
  });

test('local files parse completely, including UTF-16 names and snap references',
  {skip:!existsSync(dir)}, t => {
    const names = readdirSync(dir).filter(name => /\.template$/i.test(name));
    let pieces = 0, references = 0, unicode = 0;
    for (const name of names) {
      const data = parseBinary(readFileSync(join(dir, name)));
      const json = stringifyTemplate(data);
      assert.equal(stringifyTemplate(parseTemplate(json)), json);
      references += data.snapOverrides.length;
      if (/[^\x00-\x7f]/.test(data.name)) ++unicode;
      pieces += data.entries.length;
    }
    t.diagnostic(`${names.length} files, ${pieces} entries, ${unicode} Unicode names, ${references} snap references`);
  });

test('rejects truncated, corrupt, oversized and unrecognized binary layouts',
  {skip:noGtp}, () => {
    const original = readFileSync(gtp);
    assert.throws(() => parseBinary(original.subarray(0, 5)));
    assert.throws(() => parseBinary(original.subarray(0, original.length-8)));
    for (const i of [0, 4, 7, 8, 35, original.length-1]) {
      const bad = Buffer.from(original);
      bad[i] ^= 0xff;
      assert.throws(() => parseBinary(bad));
    }
    const extra = Buffer.concat([inflateSync(original.subarray(8)), Buffer.from([0])]);
    const modified = Buffer.concat([original.subarray(0,8), deflateSync(extra)]);
    modified.writeUInt32LE(extra.length, 4);
    assert.throws(() => parseBinary(modified), /尾部/);
  });
