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
