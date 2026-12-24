// Browser-side inverse of native.js. The caller owns the input template.
import {zlibSync} from 'fflate';
import {checkTemplate} from './exchange.js';
import {parseBinary} from './native.js';

const MiB = 1024 * 1024;
function requireNative(ok, reason) {
  if (!ok) throw new TypeError('无法导出 .template，' + reason + '。可另存 JSON 保留原数据。');
}

// These tokens precede zlib compression. Preserve the game's choice of
// zero runs, interleaved small integers, and pairs of high-nibble F bytes.
function pack(raw) {
  const out = new Uint8Array(Math.min(4 * MiB, raw.length * 2));
  let n = 0;
  for (let i = 0; i < raw.length;) {
    const c = raw[i];
    if (c === 0) {
      let run = 1;
      while (run < 14 && raw[i+run] === 0) ++run;
      if (run === 3 && raw[i+4] === 0 && raw[i+5] === 0 && raw[i+6] === 0 &&
          raw[i+8] === 0 && raw[i+9] === 0 && raw[i+10] === 0) {
        out[n++] = 0xff;
        out[n++] = raw[i+3];
        out[n++] = raw[i+7];
        i += 11;
      } else {
        out[n++] = run === 1 ? 0 : 0xf0 + run;
        i += run;
      }
    } else if (c >= 0xf0 && raw[i+1] >= 0xf0) {
      out[n++] = 0xf1;
      out[n++] = ((c & 15) << 4) | (raw[i+1] & 15);
      i += 2;
    } else {
      if (c >= 0xf0) out[n++] = 0xf0;
      out[n++] = c;
      ++i;
    }
    requireNative(n <= out.length, '打包后的数据超过 4 MiB，请拆分模板');
  }
  return out.subarray(0, n);
}

// Object key order may differ in JSON. Unlike JSON.stringify this comparison
// also catches signed zero changes, extra undefined fields and sparse arrays.
function verify(original, decoded, path) {
  if (Object.is(original, decoded)) return;
  requireNative(original && decoded && typeof original === 'object' && typeof decoded === 'object' &&
    Array.isArray(original) === Array.isArray(decoded), path + ' 回读结果与原数据不一致');
  for (const key of Object.keys(original)) {
    if (!Object.hasOwn(decoded, key)) requireNative(false, path + '.' + key + ' 为未支持的扩展字段');
    const next = path === '模板.entries' ? '第 ' + (Number(key)+1) + ' 件' : path + '.' + key;
    verify(original[key], decoded[key], next);
  }
  for (const key of Object.keys(decoded)) {
    if (!Object.hasOwn(original, key)) requireNative(false, path + ' 缺少字段 ' + key);
  }
}

/** Encode one complete ASA v1 hammer template and verify every field before returning bytes. */
export function encodeNative(t) {
  if (Array.isArray(t?.entries)) {
    requireNative(t.entries.length > 0, '模板尚未放置建筑');
    requireNative(t.entries.length <= 2000, '单锤最多支持 2,000 件，请先拆分模板');
  }
  const {errors} = checkTemplate(t);
  if (errors.length) throw new TypeError(errors.join('\n'));

  let view = new DataView(new ArrayBuffer(65536)), cursor = 0, label = '模板';
  function take(size) {
    const pos = cursor;
    cursor += size;
    if (cursor > view.byteLength) {
      requireNative(cursor <= 16 * MiB, '展开后的数据超过 16 MiB，请拆分模板');
      const buffer = new ArrayBuffer(Math.min(16 * MiB, Math.max(2 * view.byteLength, cursor)));
      new Uint8Array(buffer).set(new Uint8Array(view.buffer));
      view = new DataView(buffer);
    }
    return pos;
  }
  // Reserve first: take() can replace the DataView when the buffer grows.
  function int(n) {
    requireNative(Number.isInteger(n) && n >= -2147483648 && n <= 2147483647, label + ' 含无效的 32 位整数');
    const p = take(4);
    view.setInt32(p, n, true);
  }
  function text(s) {
    requireNative(typeof s === 'string', label + ' 缺少标准文本字段或含非文本参数');
    if (!s.length) return int(0);
    requireNative(!s.includes('\0') && !/[\uD800-\uDFFF]/u.test(s), label + ' 含空字符或无效的 Unicode 字符');
    const wide = /[^\x00-\x7f]/.test(s);
    int((wide ? -1 : 1) * (s.length + 1));
    // New ArrayBuffers are zero-initialized, including the FString terminator.
    const p = take((s.length + 1) * (wide ? 2 : 1));
    if (wide) {
      for (let i = 0; i < s.length; ++i) view.setUint16(p + 2*i, s.charCodeAt(i), true);
    } else {
      for (let i = 0; i < s.length; ++i) view.setUint8(p+i, s.charCodeAt(i));
    }
  }
  function list(xs, max, write) {
    requireNative(Array.isArray(xs) && xs.length <= max, label + ' 缺少标准数组或数组长度超过 ' + max);
    int(xs.length);
    for (const x of xs) write(x);
  }
  function skinFloat(x) {
    requireNative(Number.isFinite(x) && Object.is(x, Math.fround(x)), label + ' 的皮肤参数无法无损写入单精度浮点数');
    const p = take(4);
    view.setFloat32(p, x, true);
  }

  // The two signed 16-bit indices address a shared first-seen path table.
  // Two paths per entry and 2,000 entries keep all indices in range.
  const paths = new Map();
  for (const e of t.entries) {
    requireNative(e.skin, '皮肤路径缺失，无皮肤时请使用 None');
    for (const key of [e.structure, e.skin]) {
      if (key !== 'None' && !paths.has(key)) paths.set(key, paths.size);
    }
  }
  int(t.dataVersion);
  for (const key of ['creator','name','description','miscData']) text(t[key]);
  list(t.snapOverrides, 32768, int);
  list([...paths.keys()], 32768, text);
  int(t.entries.length);
  for (const [index, e] of t.entries.entries()) {
    label = '第 ' + (index+1) + ' 件';
    const start = take(52);
    view.setInt16(start, paths.get(e.structure), true);
    view.setInt16(start+2, e.skin === 'None' ? -1 : paths.get(e.skin), true);
    const {x,y,z} = e.loc, {pitch,yaw,roll} = e.rot;
    [x,y,z,pitch,yaw,roll].forEach((v,i) => view.setFloat64(start+4+8*i, v, true));
    int(Number(e.bIsFlipped));
    text(e.variant);
    requireNative(e.skinId >= 0 && e.skinId <= 0xffffffff, label + ' 皮肤 ID 超出已验证的无符号 32 位范围');
    const p = take(4);
    view.setUint32(p, e.skinId, true);
    int(0); // Unverified high bits of the skin identifier.
    int(e.skinVariant);
    const d = e.skinData;
    requireNative(d?.objectParams?.length === 0, label + ' 缺少 objectParams 或含原版 v1 无法保存的对象引用');
    list(d.floatParams, 4096, skinFloat);
    list(d.nameParams, 4096, text);
    list(d.stringParams, 4096, text);
    list(e.colors, 256, int);
    text(e.containerName);
    text(e.miscEntryData);
  }
  const packed = pack(new Uint8Array(view.buffer, 0, cursor));
  const compressed = zlibSync(packed);
  const bytes = new Uint8Array(8 + compressed.length);
  const header = new DataView(bytes.buffer);
  header.setUint32(0, 1, true);
  header.setUint32(4, packed.length, true);
  bytes.set(compressed, 8);
  verify(t, parseBinary(bytes), '模板');
  return bytes;
}
