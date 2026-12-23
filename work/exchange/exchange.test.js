import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import test from 'node:test';
import {checkTemplate, makeEntry, newTemplate, parseTemplate, stringifyTemplate, subsetTemplate} from './exchange.js';

const path = '/Game/PrimalEarth/Structures/TekTier/Floor_Tek.Floor_Tek_C';
const fixture = (id, part = 0) =>
  readFileSync(new URL(`../template-${id}-building-${part}.json`, import.meta.url), 'utf8');

for (const [id, part, count] of [[405,0,272], [1459,0,1635], [2054,0,390], [452,0,1987], [452,1,12]]) {
  test(`Wikily ${id}/${part} • ${count} entries • byte-exact round trip`, () => {
    const source = fixture(id, part);
    const t = parseTemplate(source);
    assert.equal(t.entries.length, count);
    assert.deepEqual(checkTemplate(t).errors, []);
    assert.equal(stringifyTemplate(t), source);
    assert.equal(stringifyTemplate(subsetTemplate(t, t.entries.map((_, i) => i))), source);
    // Change a single component on a real piece; no other edits may leak.
    const i = Math.floor(count / 2);
    const expected = JSON.parse(source);
    expected.entries[i].rot.yaw += 90;
    t.entries[i].rot.yaw += 90;
    const edited = stringifyTemplate(t);
    assert.deepEqual(parseTemplate(edited), expected);
    assert.equal(edited, JSON.stringify(expected));
  });
}

test('new v1 objects reproduce the complete field order and defaults of a real unskinned foundation', () => {
  const real = parseTemplate(fixture(452, 1));
  const first = real.entries[0];
  const entry = makeEntry(path, first.loc, first.rot);
  assert.deepEqual(entry, first);
  assert.equal(JSON.stringify(entry), JSON.stringify(first));
  const t = newTemplate('深海别院');
  assert.deepEqual(Object.keys(t), Object.keys(real));
  assert.equal(t.creator, 'Player');
  assert.match(checkTemplate(t).warnings.join(), /为空/);
  t.entries.push(entry, makeEntry(path, {x: 20}, {yaw: 0.001}));
  assert.deepEqual(t.entries[1].loc, {x:20, y:0, z:0});
  assert.deepEqual(t.entries[1].rot, {pitch:0, yaw:0.001, roll:0});
  entry.skinData.floatParams.push(2);
  entry.colors.push(1);
  entry.loc.x = 0.01;
  assert.notEqual(entry.loc.x, first.loc.x);
  assert.deepEqual(t.entries[1].skinData.floatParams, []);
  assert.deepEqual(t.entries[1].colors, []);
  assert.deepEqual(parseTemplate('\uFEFF \n' + stringifyTemplate(t) + '\r\n'), t);
});

test('retains original local coordinates, remaps snap overrides and detaches nested data', () => {
  const t = parseTemplate(fixture(1459));
  assert.deepEqual(t.snapOverrides, [277,278]);
  const sub = subsetTemplate(t, [278,9,277]);
  assert.deepEqual(sub.snapOverrides, [2,0]);
  assert.deepEqual(sub.entries, [t.entries[278], t.entries[9], t.entries[277]]);
  assert.deepEqual(subsetTemplate(t,[278,1]).snapOverrides, [0]);
  assert.deepEqual(subsetTemplate(t,[3,5]).snapOverrides, []);
  sub.entries[0].skinData.stringParams.push('edited');
  sub.entries[0].loc.z = 50;
  assert.equal(stringifyTemplate(t), fixture(1459));
  for (const ids of [[3,3], [-1], ['1'], [3.4], [1635]]) assert.throws(() => subsetTemplate(t, ids));
});

test('preserves opaque extension data without introducing editor fields', () => {
  const t = newTemplate('扩展');
  t.extra = {names:['A', 'B'], count:0};
  const e = makeEntry('/Plugin/Test/Test.Test_C');
  e.unknown = ['abc', null, {id: 4321009999}];
  e.rot.extra = 2;
  e.loc.x = 1.2345678901234567;
  e.skinData.futureParam = {id:99};
  t.entries.push(e);
  const source = JSON.stringify(t);
  const parsed = parseTemplate(source);
  const warnings = checkTemplate(parsed, new Set([path])).warnings.join();
  assert.match(warnings, /未知扩展/);
  assert.match(warnings, /模组/);
  assert.match(warnings, /未匹配 1 种/);
  assert.equal(stringifyTemplate(parsed), source);
  const subset = subsetTemplate(parsed,[0]);
  assert.equal(stringifyTemplate(subset), source);
  subset.extra.names.push('C');
  assert.equal(stringifyTemplate(parsed), source);
  if (JSON.rawJSON) {
    const wide = source.replace('4321009999', '18446744073709551615');
    assert.equal(stringifyTemplate(subsetTemplate(parseTemplate(wide), [0])), wide);
  }
});

test('version, invalid transforms and malformed references fail before data loss', () => {
  for (const junk of ['', ' ', '[]', 'null', '{,', '{"dataVersion":2,"entries":[]}', '{"dataVersion":1}']) {
    assert.throws(() => parseTemplate(junk));
  }
  const t = newTemplate();
  t.entries.push(makeEntry(path));
  for (const incorrect of [null, [-1], [1], [0.5], ['0']]) {
    assert.throws(() => parseTemplate(JSON.stringify({...t, snapOverrides: incorrect})));
  }
  for (const bad of [null, {}, {structure:'',loc:{},rot:{}}, {...makeEntry(path),colors:'0'}, {...makeEntry(path),skinData:null}]) {
    assert.throws(() => parseTemplate(JSON.stringify({...t, entries:[bad]})));
  }
  assert.throws(() => stringifyTemplate({...t, future:Infinity}));
  t.entries[0].rot.pitch = NaN;
  assert.throws(() => stringifyTemplate(t));
  assert.throws(() => parseTemplate(JSON.stringify(t)));
});

test('warns only above the vanilla cap, and retains all entries for splitting', () => {
  const t = newTemplate();
  t.entries = Array.from({length:2000}, (_, x) => makeEntry(path, {x}));
  assert.deepEqual(checkTemplate(t), {errors:[], warnings:[]});
  t.entries.push(makeEntry(path, {x: 2000}));
  const loaded = parseTemplate(stringifyTemplate(t));
  assert.match(checkTemplate(loaded).warnings.join(), /2001.*2000/);
  assert.equal(subsetTemplate(loaded,[2000]).entries[0].loc.x, 2000);
});
