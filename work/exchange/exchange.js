// ASA Template Hammer v1.  Editor state belongs outside this interchange object.
const LIMIT = 2000;
const XYZ = ['x', 'y', 'z'];
const ROT = ['pitch', 'yaw', 'roll'];
const SKIN_ARRAYS = ['floatParams', 'stringParams', 'objectParams', 'nameParams'];
const CLASS_PATH = /^\/[^/.\s]+(?:\/[^/.\s]+)+\.[^/.\s]+_C$/i;
const record = v => v !== null && typeof v === 'object' && !Array.isArray(v);
const vector = (v, keys) => record(v) && keys.every(k => Number.isFinite(v[k]));
const text = v => typeof v === 'string';

export function newTemplate(name = '未命名建筑') {
  return {
    dataVersion: 1, name, creator: 'Player', description: '', miscData: '',
    snapOverrides: [], entries: []
  };
}

export function makeEntry(structure, loc = {}, rot = {}) {
  return {
    structure,
    loc: {x: loc.x ?? 0, y: loc.y ?? 0, z: loc.z ?? 0},
    rot: {pitch: rot.pitch ?? 0, yaw: rot.yaw ?? 0, roll: rot.roll ?? 0},
    bIsFlipped: false, variant: 'None', skin: 'None', skinId: 0, skinVariant: 0,
    skinData: {floatParams: [], stringParams: [], objectParams: [], nameParams: []},
    colors: [], containerName: '', miscEntryData: ''
  };
}

const ROOT_KEYS = Object.keys(newTemplate());
const ENTRY_KEYS = Object.keys(makeEntry(''));
const extras = (obj, keys) => Object.keys(obj).some(key => !keys.includes(key));

/**
 * Structural checks only. The optional Set of known class paths belongs to the
 * caller's local catalog. Server support, terrain and placement are separate.
 */
export function checkTemplate(t, knownPaths) {
  const errors = [], warnings = [];
  const result = {errors, warnings};
  if (!record(t)) {
    errors.push('模板根节点应是 JSON 对象。');
    return result;
  }
  if (t.dataVersion !== 1) errors.push('只支持 dataVersion 为 1 的模板锤数据。');
  if (!Array.isArray(t.entries)) {
    errors.push('缺少建筑列表 entries，或它不是数组。');
    return result;
  }
  const n = t.entries.length;
  if (!n) warnings.push('模板暂时为空，请放置建筑件后再导入游戏。');
  if (n > LIMIT) warnings.push(`共 ${n} 件，超过原版每份 ${LIMIT} 件的上限，请拆分后导入。`);
  if (!text(t.name) || !t.name.trim()) warnings.push('建议填写模板名称，方便在游戏内查找。');
  for (const key of ['name', 'creator', 'description', 'miscData']) {
    if (Object.hasOwn(t, key) && !text(t[key])) errors.push(`模板字段 ${key} 应为文本。`);
  }
  if (Object.hasOwn(t, 'snapOverrides') && (!Array.isArray(t.snapOverrides) ||
      t.snapOverrides.some(i => !Number.isInteger(i) || i < 0 || i >= n))) {
    errors.push('snapOverrides 包含无效建筑下标，或它不是数组。');
  }

  let malformed = 0, incomplete = ROOT_KEYS.some(k => !Object.hasOwn(t, k));
  let extended = extras(t, ROOT_KEYS), oddPaths = 0, modParts = 0, missing = 0;
  const missingPaths = new Set(), skinIds = new Set();
  let skins = 0;
  function invalid(i, reason) {
    if (++malformed <= 4) errors.push(`第 ${i+1} 件${reason}。`);
  }
  for (let i = 0; i < n; ++i) {
    const e = t.entries[i];
    if (!record(e) || !text(e.structure) || !e.structure.trim() || e.structure === 'None') {
      invalid(i, '缺少建筑类路径 structure');
      continue;
    }
    if (!vector(e.loc, XYZ) || !vector(e.rot, ROT)) {
      invalid(i, '的 loc 坐标或 rot 旋转不完整，或含非有限数值');
      continue;
    }
    if (!CLASS_PATH.test(e.structure)) ++oddPaths;
    else if (!e.structure.startsWith('/Game/')) ++modParts;
    if (knownPaths && !knownPaths.has(e.structure)) {
      missingPaths.add(e.structure);
      ++missing;
    }
    if (Object.hasOwn(e, 'bIsFlipped') && typeof e.bIsFlipped !== 'boolean') {
      invalid(i, '的 bIsFlipped 应为布尔值');
    }
    for (const key of ['skinId', 'skinVariant']) {
      if (Object.hasOwn(e, key) && !Number.isSafeInteger(e[key])) invalid(i, `的 ${key} 应为安全整数`);
    }
    for (const key of ['variant', 'skin', 'containerName', 'miscEntryData']) {
      if (Object.hasOwn(e, key) && !text(e[key])) invalid(i, `的 ${key} 应为文本`);
    }
    if (Object.hasOwn(e, 'colors') && (!Array.isArray(e.colors) || !e.colors.every(Number.isInteger))) {
      invalid(i, '的 colors 应为整数数组');
    }
    if (Object.hasOwn(e, 'skinData')) {
      if (!record(e.skinData) || SKIN_ARRAYS.some(k => Object.hasOwn(e.skinData, k) && !Array.isArray(e.skinData[k]))) {
        invalid(i, '的皮肤参数 skinData 格式错误');
      } else {
        extended ||= extras(e.skinData, SKIN_ARRAYS);
        incomplete ||= SKIN_ARRAYS.some(k => !Object.hasOwn(e.skinData, k));
      }
    }
    if ((e.skin && e.skin !== 'None') || e.skinId) ++skins;
    if (Number.isSafeInteger(e.skinId) && e.skinId > 0) skinIds.add(e.skinId);
    incomplete ||= ENTRY_KEYS.some(k => !Object.hasOwn(e, k));
    extended ||= extras(e, ENTRY_KEYS) || extras(e.loc, XYZ) || extras(e.rot, ROT);
  }
  if (malformed > 4) errors.push(`另有 ${malformed - 4} 处建筑数据错误。`);
  if (incomplete) warnings.push('缺少部分标准字段，已保持原状，游戏兼容性待确认。');
  if (extended) warnings.push('含未知扩展字段，已原样保留。拆分时请核对可能的额外引用。');
  if (oddPaths) warnings.push(`${oddPaths} 件使用非常规建筑类路径，请核实游戏是否能识别。`);
  if (modParts) warnings.push(`${modParts} 件来自 /Game/ 以外的路径，请确认服务器已加载对应模组。`);
  if (missing) warnings.push(`本机目录未匹配 ${missingPaths.size} 种建筑，共 ${missing} 件，原始数据已保留。`);
  if (skins) {
    const ids = [...skinIds];
    const note = ids.length ? `，含皮肤 ID ${ids.slice(0, 5).join('、')}${ids.length > 5 ? ' 等' : ''}` : '';
    warnings.push(`${skins} 件带皮肤${note}。请核对所需内容，成品外观以游戏为准。`);
  }
  return result;
}

function requireValid(t) {
  const {errors} = checkTemplate(t);
  if (errors.length) throw new TypeError(errors.join('\n'));
  return t;
}

function readJSON(source) {
  return JSON.parse(source, (key, value, context) => {
    if (typeof value !== 'number') return value;
    if (!Number.isFinite(value)) throw new RangeError('模板含超出数值范围的数字。');
    // Don't round a large integer identifier in an extension field to 53 bits.
    if (Number.isInteger(value) && !Number.isSafeInteger(value)) {
      if (context?.source && JSON.rawJSON && /^-?\d+$/.test(context.source)) {
        return JSON.rawJSON(context.source);
      }
      throw new RangeError('无法无损读取模板中的大整数，请使用新版浏览器。');
    }
    return value;
  });
}

export function parseTemplate(source) {
  if (!text(source) || !source.trim()) throw new TypeError('请粘贴模板 JSON，或选择模板文件。');
  let t;
  try {
    t = readJSON(source.trim());
  } catch (error) {
    if (!(error instanceof SyntaxError)) throw error;
    throw new SyntaxError('模板 JSON 格式错误，请确认复制了完整内容。');
  }
  return requireValid(t);
}

export function stringifyTemplate(t) {
  requireValid(t);
  return JSON.stringify(t, (k, v) => {
    if ((typeof v === 'number' && !Number.isFinite(v)) ||
        ['undefined', 'function', 'symbol', 'bigint'].includes(typeof v)) {
      throw new TypeError('模板包含无法无损导出的数据。');
    }
    return v;
  });
}

/**
 * Indices are zero-based, in the requested output order. Keep local coordinates
 * for aligning separate parts. Only reindex known snap references. Unrecognized
 * extension payloads are opaque. Verify placement in ASA after splitting.
 */
export function subsetTemplate(t, indices) {
  requireValid(t);
  if (!Array.isArray(indices)) throw new TypeError('请选择要保留的建筑下标数组。');
  const map = new Map();
  for (const index of indices) {
    if (!Number.isInteger(index) || index < 0 || index >= t.entries.length) {
      throw new RangeError('子模板下标越界。');
    }
    if (map.has(index)) throw new RangeError('子模板不能重复选择同一建筑下标。');
    map.set(index, map.size);
  }
  const result = {...t, entries: indices.map(i => t.entries[i])};
  if (t.snapOverrides) {
    result.snapOverrides = t.snapOverrides.filter(i => map.has(i)).map(i => map.get(i));
  }
  // Cloning via the wire format keeps raw large integers and isolates nested
  // skin parameters, colors and unknown fields from subsequent edits.
  return readJSON(stringifyTemplate(result));
}
