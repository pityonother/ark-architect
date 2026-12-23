// Read-only adapter for the observed ASA v1 .template format. There is no
// binary writer. Unknown record layouts are rejected, never partly imported.
import {unzlibSync} from 'fflate';
import {checkTemplate, makeEntry} from './exchange.js';

const MiB = 1024 * 1024;
const utf16 = new TextDecoder('utf-16le', {fatal:true, ignoreBOM:true});
const ascii = new TextDecoder('utf-8', {fatal:true, ignoreBOM:true});
function requireFormat(ok, issue) {
  if (!ok) throw new TypeError(`无法读取 .template 文件，${issue}。请尝试在游戏里用模板锤导出 JSON。`);
}

// fflate checks the zlib header but does not verify its Adler-32 trailer.
function adler32(bytes) {
  let a = 1, b = 0;
  for (const v of bytes) {
    a = (a + v) % 65521;
    b = (b + a) % 65521;
  }
  return b * 65536 + a;
}

function unpack(bytes) {
  requireFormat(bytes instanceof Uint8Array && bytes.length >= 16 && bytes.length <= 8 * MiB, '文件长度异常');
  const header = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  requireFormat(header.getUint32(0, true) === 1, '仅支持外层版本 1');
  const size = header.getUint32(4, true);
  requireFormat(size >= 8 && size <= 4 * MiB, '解压长度异常');
  let packed;
  try {
    // One spare byte distinguishes oversized streams from an exact fit.
    packed = unzlibSync(bytes.subarray(8), {out:new Uint8Array(size + 1)});
  } catch {
    requireFormat(false, '压缩数据不完整或不可读');
  }
  requireFormat(packed.length === size && adler32(packed) === header.getUint32(bytes.length - 4, false),
    '压缩数据长度或校验值不符');

  const buf = new Uint8Array(Math.min(16 * MiB, packed.length * 14));
  let p = 0, n = 0;
  while (p < packed.length) {
    const c = packed[p++];
    if (c < 0xf0) {
      buf[n++] = c;
    } else if (c === 0xf0) {
      requireFormat(packed[p] >= 0xf0, '转义字节错误');
      buf[n++] = packed[p++];
    } else if (c === 0xf1) {
      // Two consecutive bytes with high nibble F.
      const d = packed[p++];
      buf[n++] = 0xf0 | (d >> 4);
      buf[n++] = 0xf0 | (d & 15);
    } else if (c === 0xff) {
      // Small consecutive little-endian integers: 000 A 000 B 000.
      n += 3;
      buf[n++] = packed[p++];
      n += 3;
      buf[n++] = packed[p++];
      n += 3;
    } else {
      n += c - 0xf0; // 2..14 zeros
    }
    requireFormat(p <= packed.length && n <= buf.length, '展开后的数据过长或损坏');
  }
  return new DataView(buf.buffer, 0, n);
}

export function parseBinary(bytes) {
  const view = unpack(bytes);
  let cursor = 0;
  function take(n) {
    const start = cursor;
    cursor += n;
    requireFormat(cursor <= view.byteLength, '数据提前结束');
    return start;
  }
  const int = () => view.getInt32(take(4), true);
  const short = () => view.getInt16(take(2), true);
  const number = () => view.getFloat64(take(8), true);
  function skinFloat() {
    const n = view.getFloat32(take(4), true);
    requireFormat(Number.isFinite(n), '皮肤参数含非有限数值');
    return n;
  }
  function array(read, max) {
    const count = int();
    requireFormat(count >= 0 && count <= max, '列表长度异常或包含不支持的扩展参数');
    return Array.from({length:count}, read);
  }
  // UE FString includes its terminator in the count. Negative lengths count
  // UTF-16 code units. Do not guess an ANSI code page for non-ASCII bytes.
  function string() {
    const len = int();
    if (!len) return '';
    const width = len < 0 ? 2 : 1;
    const size = Math.abs(len) * width;
    const begin = take(size);
    const body = new Uint8Array(view.buffer, begin, size - width);
    requireFormat(view.getUint8(cursor-1) === 0 && (width === 1 || view.getUint8(cursor-2) === 0),
      '字符串缺少结束符');
    requireFormat(width === 2 || !body.some(b => b > 127), '存在无法确定字符集的单字节文本');
    try {
      return (width === 2 ? utf16 : ascii).decode(body);
    } catch {
      requireFormat(false, '字符串编码损坏');
    }
  }

  const dataVersion = int();
  requireFormat(dataVersion === 1, '只支持模板数据版本 1');
  const creator = string(), name = string(), description = string(), miscData = string();
  const snapOverrides = array(int, 32768);
  const paths = array(string, 32768);
  function entry() {
    const structure = short(), skin = short();
    requireFormat(paths[structure] && (skin === -1 || paths[skin]), '建筑类或皮肤索引越界');
    const loc = {x:number(), y:number(), z:number()};
    const rot = {pitch:number(), yaw:number(), roll:number()};
    const flip = int();
    requireFormat(flip === 0 || flip === 1, '翻转标记异常');
    const e = makeEntry(paths[structure], loc, rot);
    e.bIsFlipped = flip === 1;
    e.variant = string();
    e.skin = skin === -1 ? 'None' : paths[skin];
    e.skinId = view.getUint32(take(4), true);
    requireFormat(int() === 0, '含未验证的高位皮肤数据');
    e.skinVariant = int();
    // UE 5.8.3 PrimalStructureTemplate serializes Float, Name, String, in
    // that order. Paired native samples include a skinned door in #212.
    // Object references aren't a fourth array in this v1 on-disk layout.
    e.skinData.floatParams = array(skinFloat, 4096);
    e.skinData.nameParams = array(string, 4096);
    e.skinData.stringParams = array(string, 4096);
    e.colors = array(int, 256);
    e.containerName = string();
    e.miscEntryData = string();
    return e;
  }
  const entries = array(entry, 32768);
  requireFormat(cursor === view.byteLength, '含未验证的尾部字段');
  const t = {dataVersion, name, creator, description, miscData, snapOverrides, entries};
  const {errors} = checkTemplate(t);
  if (errors.length) throw new TypeError(errors.join('\n'));
  return t;
}
