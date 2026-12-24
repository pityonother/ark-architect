"""Convert authored UE material inputs into linear, independently tiled maps.

Inputs are resolved *after* component overrides. Do not use the parent
material's texture list as if every default/switch were enabled.
"""
import math
import re
import numpy as np
from PIL import Image


def normal_pixels(img):
    # BC5 stores X/Y only. Reconstruct the positive hemisphere after resizing,
    # including on the odd tile border where a filter can overshoot the circle.
    xy = np.asarray(img, dtype=np.float32)[:, :, :2] / 127.5 - 1
    length2 = np.sum(xy * xy, axis=2, keepdims=True)
    xy /= np.sqrt(np.maximum(1, length2))
    xyz = np.concatenate((xy, np.sqrt(np.maximum(0, 1 - length2))), axis=2)
    return Image.fromarray(np.rint((xyz + 1) * 127.5).astype('uint8'))


def scalar(d, names, fallback=None):
    return next((d[k] for k in names.split()
                 if type(d.get(k)) in (float, int) and math.isfinite(d[k])), fallback)


def pin(d, names):
    return next((d[k] for k in names.split()
                 if isinstance(d.get(k), str) and d[k].startswith('/')), '')


def rgb(v):
    return isinstance(v, list) and len(v) == 3 and all(
        isinstance(c, (int, float)) and math.isfinite(c) and c >= 0 for c in v)


def surface_color(mat, path, d):
    if path.startswith('/Skins_ModernPlaster/') and rgb(d.get('basecolortint')):
        # An almost-black multiplier is intentional on the aluminum trim.
        # The general near-black safety fallback would bleach this slot.
        if max(d['basecolortint']) > 0:
            mat['color'] = d['basecolortint']
    if path.startswith('/Skins_ModernPlaster/') and '_AH_' in pin(d, 'diffuse'):
        # This brick albedo packs height in alpha. The mask used by the UE
        # master is computed separately, and alpha testing height opens holes.
        mat.pop('mask', None)
    if not path.startswith('/DollhouseDeluxe/'):
        return
    # Multiply Color is a brightness control for the optional whitening
    # branch. It is not the initial paint on a white surface.
    if rgb(d.get('albedo')):
        mat['color'] = d['albedo']
    if d.get('switchiscolorized') is False:
        return
    mask = pin(d, 'colorizationmask')
    # Deluxe uses slots 4 and 5 in reverse order relative to ModernPlaster.
    for i, name in enumerate(('Red','Green','Blue','Cyan','Yellow','Magenta')):
        if mask not in (f'/DollhouseDeluxe/Textures/T_{name}_VT',
                        f'/DollhouseDeluxe/Textures/T_{name}'):
            continue
        mat['dyeSlot'] = i
        color = d.get('color'+str(i))
        if rgb(color) and scalar(d, f'usingcolor{i}', 1) > 0:
            mat['color'] = color
        break


def bind_surface(cache, mat, path, d):
    if not path or mat.get('alpha') == 0:
        return
    for key, field in [('metal','metalness'), ('rough','roughness')]:
        lo = scalar(d, field+'min min'+field)
        hi = scalar(d, field+'max max'+field)
        if lo is not None and lo == hi and 0 <= lo <= 1:
            mat[key] = lo
    if path.startswith('/DaniTechModernConcrete/'):
        mat['metal'] = scalar(d, 'metalicparam', mat['metal'])
        mat['rough'] = scalar(d, 'roughparam', mat['rough'])

    normal = pin(d, 'normalmap normal normaltexture uv0normal normals n texturenormalmaphappybara')
    strength = scalar(d, 'normalstrength modelnormalintensity normaleffectparam', 1)
    plaster = path.startswith('/Skins_ModernPlaster/')
    tile = scalar(d, 'uvtiling tiling' if plaster else 'uvtiling', 1)
    if not 0 < tile <= 128:
        tile = 1
    if tile != 1 and mat.get('map') and (plaster or path.startswith(('/ElvenStructureSkins/', '/DollhouseDeluxe/'))):
        mat['albedoTile'] = tile
    if normal and strength and not re.search('(?i)(flat|default)_?normal',normal):
        tex = cache.image(normal,'normal')
        if tex:
            mat['norm'] = tex
            mat['normStrength'] = max(-4, min(4, strength))
            if tex in cache.atlas:
                mat['normXY'] = cache.atlas[tex]
            if tile != 1:
                mat['normTile'] = tile

    # The native Frontier atlases use Metal / Rough / Occlusion, the
    # opposite red/blue order from glTF and explicit ORM mod textures.
    layered = pin(d,'layered')
    if path.startswith('/Game/Packs/Frontier/') and layered.endswith('_UDIM_Layered'):
        tex = cache.image(layered,'kit-layered')
        if tex:
            mat.update(orm=tex, ao=tex, rough=1, metal=1, surfaceXY=cache.atlas[tex])
        return
    packed = pin(d, 'orm ormmap occlusionroughnessmetallic')
    inputs = {'ao':pin(d,'aomap ao ambientocclusionmap ambientocclusion ambiento aotexture occlusion'),
              'roughMap':pin(d,'roughnessmap roughnesstexture roughness r'),
              'metalMap':pin(d,'metallicmap metallictexture metalic metallic metalnessmap m')}
    if path.startswith('/DollhouseDeluxe/'):
        for field, switch in [('ao','useaomap'),('metalMap','usemetallicmap'),('roughMap','useroughnessmap')]:
            if d.get('switch'+switch) is False:
                inputs[field]=''
    def orm(p):
        return re.search(r'(?i)(?:occlusion_?roughness_?metallic|(?<!n)orm|_arm)(?:$|_)', p.rsplit('/',1)[-1])
    if not packed:
        packed = next((p for p in (layered, pin(d,'roughnessmetalic'), *inputs.values()) if orm(p)), '')
    if packed:
        tex = cache.image(packed,'channels')
        if tex:
            mat.update(orm=tex, ao=tex, rough=1, metal=1)
            if path.startswith('/ElvenStructureSkins/'):
                mat['metal'] = max(0, min(1, scalar(d, 'metallic', 1)))
            if tile != 1:
                mat['surfaceTile'] = tile
            if tex in cache.atlas:
                mat['surfaceXY'] = cache.atlas[tex]
    else:
        mr = pin(d, 'metallicroughness roughnessmetalic')
        if mr:
            inputs.update(roughMap=mr, metalMap=mr)
        for k, p in inputs.items():
            if not p or (k == 'ao' and p.endswith(('/T_White_VT','/T_White'))):
                continue
            # Don't treat an unrelated color/normal import, or a custom
            # channel pack with unknown order, as three identical signals.
            if re.search(r'(?i)(?:_n|_bc|_rma|_mra|_mro|_cm|_mask|_normal|_basecolor)(?:_vt)?$',p):
                continue
            shared = inputs['roughMap'] == inputs['metalMap'] == p
            tex = cache.image(p,'channels' if shared else 'scalar')
            if tex:
                mat[k] = tex
                if k == 'metalMap':
                    mat['metal'] = 1
                if k == 'roughMap':
                    mat['rough'] = 1
    if mat.get('ao'):
        mat['aoStrength'] = min(1,max(0,scalar(d,'aomapintensity aomult ambientocclusionmultiply',1)))
    if mat['kind'] == 'plain' and any(mat.get(k) for k in ('norm','orm',*inputs)):
        mat['kind'] = 'local'
