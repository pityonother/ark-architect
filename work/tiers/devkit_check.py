"""Validate the installed ASA editor's placement branches and reread Blueprint assets.
No engine startup, game connection, asset writes or process inspection.
Run from work with python -B tiers/devkit_check.py. Fail closed on a build change.
"""
from __future__ import annotations
import hashlib, json, struct, sys
from pathlib import Path
from collections import Counter
here = Path(__file__).resolve().parent
work = here.parent
out = work / 'output' / 'compat'
sys.path[:0] = [str(work / p) for p in ('order','native/deps','collision','snap')]
import read as pdb
import pefile, capstone
import catalog as bp
import extract as shapes
extra = {
    'Bool': ['bIgnoreEncroachingDissimilarStructureTypes','bTraceThruEncroachmentPoints',
             'bIgnoreSnappedToOtherFloorStructures','bUseBPCustomPlacementOffset',
             'bDontSetStructureCollisionChannels','bStructureUseAltCollisionChannel',
             'bStructureSkinChangesCollision'],
    'Int': ['TraceIgnoreStructuresWithTypeFlags','bTraceCheckOnlyUseStructuresWithTypeFlags']
}
def write(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf8')
def read(path):
    return json.loads(path.read_bytes())
def symbol(nm):
    buf,obj=pdb.info()
    pdb.check(pdb.proc('SymFromName',pdb.b,pdb.p,pdb.s,pdb.p)(pdb.h,nm.encode(),buf))
    return obj.address-pdb.base,obj.size
def check_dll():
    pe=pefile.PE(str(pdb.dll),fast_load=True)
    cs=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64)
    checks={}
    def instruction(addr,offset,expected):
        loc=addr+offset
        i=next(cs.disasm(pe.get_data(loc,16),loc))
        code=i.mnemonic+' '+i.op_str
        assert expected in code,(hex(addr),hex(offset),expected,code)
        checks[hex(addr)+'+'+hex(offset)]=code
        return i
    def call(a,off,target):
        i=instruction(a,off,'call ')
        if i.op_str.startswith('0x'):
            dst=int(i.op_str,16)
        else:
            dst=i.address+i.size+int(i.op_str.split('+ ')[-1][:-1],16)
        nm=pdb.sym(dst)[0]
        assert target in nm,(target,nm)
        checks[hex(a)+'+'+hex(off)]='call '+target
        return dst
    def field(c,k,o,bit=None):
        t=next(i for i in pdb.fields(pdb.typeid(c)) if pdb.name(i)==k)
        assert (pdb.prop(t,10),pdb.prop(t,14))==(o,bit),(k,pdb.prop(t,10),pdb.prop(t,14))
        checks[c+'.'+k]=[hex(o),bit]
    cls='APrimalStructure'
    sparse='FPrimalStructureSparseClassData'
    tpl='APrimalStructureTemplate'
    actor=symbol(cls+'::'+cls)[0]
    ctor=symbol(sparse+'::'+sparse)[0]
    allowed=symbol(cls+'::IsAllowedToBuild')[0]
    near=symbol(cls+'::GetNearbyFoundation')[0]
    for k,off in [('StructureSnapTypeFlags',0xf64),('PlacementEncroachmentCheckOffset',0xd48),
                  ('PlacementEncroachmentBoxExtent',0xd60),('PlacementTraceScale',0xd78),
                  ('SnapAlternatePlacementTraceScale',0xd90),('PlacedOnFloorStructure',0xe88)]:
        field(cls,k,off)
    for k,off,bit in [('PlacementTraceRotOffset',0x2c8,None),
            ('bUsePlacementCollisionCheck',0x777,0),('bSnappingRequiresNearbyFoundation',0x777,3),
            ('bUseMeshOverlapInsteadOfEncroachmentPoints',0x772,7),('bTraceThruEncroachmentPoints',0x772,6),
            ('bIgnoreEncroachingDissimilarStructureTypes',0x786,0),('bUseBPCustomPlacementOffset',0x786,2),
            ('bDisablePlacementOnStructureFloors',0x776,6),('bIgnoreSnappedToOtherFloorStructures',0x77a,1),
            ('EncroachmentCheckIgnoreStructureTypeTags',0x118,None),('TraceIgnoreStructuresWithTypeFlags',0x754,None),
            ('bTraceCheckOnlyUseStructuresWithTypeFlags',0x760,None),
            ('MaximumFoundationSupport2DBuildDistance',0x700,None),('AdditionalFoundationSupportDistanceForLinkedStructures',0x704,None)]:
        field(sparse,k,off,bit)
    for off,expected in [(0x18,'xor edi, edi'),(0x6c0,'[rbx + 0x754], rdi'),(0x6c7,'[rbx + 0x75c], rdi'),
                         (0x6fe,'or al, 1'),(0x700,'[rbx + 0x786], al'),(0x7ab,'xor eax, eax'),
                         (0x7af,'[rbx + 0x772], al'),(0x807,'or al, 9'),(0x809,'[rbx + 0x777], al'),
                         (0x80f,'[rbx + 0x700], 0x446d8000')]:
        instruction(ctor,off,expected)
    for off,expected in [(0x34,'xor ebp, ebp'),(0xe08,'0x4039000000000000'),(0xe12,'+ 0xd58]'),
                         (0xe19,'0x403e000000000000'),(0xe23,'+ 0xd60]'),(0xe38,'0x3ff0000000000000'),
                         (0xe42,'+ 0xd78]')]:
        instruction(actor,off,expected)
    for k,off in [('AutoBuildBatchSize',0x1760),('AutoBuildBatchDelay',0x1764),
                  ('DisabledIndices',0x1990),('BuiltIndices',0x19f0)]:
        field(tpl,k,off)
    for k,bit in [('bSnapToUseAlternatePlacemenTraceScale',3),('bAttachToDisableEncroachmentCheck',4),
                  ('bIgnoreParentEncroachmentCheck',5)]:
        field('FPrimalStructureSnapPoint',k,0x58,bit)
    field('AShooterGameState','bDisableStructurePlacementCollision',0xddb)
    field('FPlacementData','bDisableEncroachmentCheck',0xa0,1)
    main=symbol(tpl+'::'+tpl)[0]
    instruction(main,0x3cb,'0x1760], 5')
    instruction(main,0x3d5,'0x1764], 0x40000000')
    collect=symbol(tpl+'::GetAutoBuildBatch')[0]
    for off,s in [(0x50,'0x1990'),(0x78,'0x19f0'),(0x1d1,'0x1760'),(0x1de,'0x1940')]:
        instruction(collect,off,s)
    first=call(collect,0xda,'::GetEntryBuildData')
    second=call(symbol(tpl+'::TryBuildBatch')[0],0xc9,'::TryBuildEntry')
    gate=call(second,0xfc,'::CanBuildTemplateEntry')
    assert gate==call(first,0xbb,'::CanBuildTemplateEntry')
    instruction(gate,0xa62,'call qword ptr [r10 + 0x13c0]')
    vft=symbol(cls+"::\x60vftable'")[0]
    assert struct.unpack('<Q',pe.get_data(vft+0x13c0,8))[0]-pe.OPTIONAL_HEADER.ImageBase==allowed
    for off,s in [(0xbb4,'0xddb]'),(0x1540,'0xa0], 2'),(0x155a,'0x777], 1'),
                  (0x15ff,'0x58], 0x20'),(0x166f,'0x58], 0x20'),(0x16f8,'0x58], 8'),
                  (0x1788,'0x40], 0'),(0x17c5,'0xa0], 1'),(0x17df,'0x77d], 1'),(0x246e,'0xfa9]'),
                  (0x2491,'0xa0], 1'),(0x24ab,'0x777], 8')]:
        instruction(allowed,off,s)
    assert call(allowed,0x24ef,'::GetNearbyFoundation')==near
    instruction(near,0x845,'0x704]')
    instruction(near,0x880,'addss xmm8, dword ptr [rax + 0x700]')
    instruction(near,0x88d,'comisd xmm1, xmm6')
    instruction(near,0x891,'seta al')
    call(near,0x948,'::Internal_IsInSnapChain')
    adjust=call(allowed,0x175c,'::GetAdjustedPlacementTraceLoc')
    instruction(adjust,0x5a,'0x80], 0')
    call(adjust,0x234,'::BPCustomPlacementOffset')
    probe=call(allowed,0x17b8,'::CheckNotEncroaching')
    for off,s in [(0x116,'0xddb]'),(0x13a,'0x772]'),(0x56c,'0xd78]'),(0x587,'0xd90]'),
                  (0x5b0,'0xd60]'),(0x5d4,'0x2c8]'),(0x5ec,'0xd48]'),(0x7eb,'0x772], 0x40'),
                  (0x709,'mov r9b, 1'),(0x1159,'cmp ebx, 0x1b'),(0x11f2,'0x20], 1'),(0x1411,'0x28], 1')]:
        instruction(probe,off,s)
    call(probe,0x71a,'FCollisionQueryParams')
    for off,s in [(0x6cd,'RotateVector'),(0x776,'VectorMatrixMultiply'),(0x118d,'RotateVector'),
                  (0x1209,'OverlapMultiByChannel'),(0x1431,'SweepSingleByChannel'),
                  (0x14dc,'SweepSingleByChannel'),(0x4f2,'ComponentOverlapMulti')]:
        call(probe,off,s)
    v=call(probe,0x123a,'::IsValidEncroachment')
    f=call(v,0xca,'::IsValidEncroachment')
    assert f==call(probe,0x147c,'::IsValidEncroachment')
    for off,s in [(0x1a3,'cmp rsi, r14'),(0x1b2,'0x58]'),(0x210,'0x77a], 2'),(0x229,'0x776], 0x40'),
                  (0x236,'0xe88]'),(0x2c8,'0x760]'),(0x2e7,'0xf64]'),(0x2fd,'0x754]'),(0x31b,'0xf64]'),
                  (0x3d5,'0x118]'),(0x447,'0x786], 1'),(0x45a,'cmp eax, 0x2000'),(0x461,'0xf64]'),
                  (0x483,'cmove r14d, r12d')]:
        instruction(f,off,s)
    call(f,0x430,'::HasStructureTags')
    call(f,0x46c,'::IsUnderwaterBase')
    call(f,0x478,'::IsReverseVacuumCompartment')
    seed=instruction(probe,0x796,'lea r14, [rip + ')
    ptr=seed.address+seed.size+int(seed.op_str.split('+ ')[-1][:-1],16)
    assert pdb.sym(ptr)[:2]==('PlacementTraceDirections',27*24)
    src=list(struct.iter_unpack('<3d',pe.get_data(ptr,27*24)))
    assert set(src)=={(x,y,z) for x in (-1,0,1) for y in (-1,0,1) for z in (-1,0,1)}
    directions=[list(map(int,v)) for v in src]
    engine=pdb.dll.with_name('ShooterGameEditor-Engine.dll')
    original=pdb.base
    try:
        pdb.base=pdb.check(pdb.proc('SymLoadModuleEx',pdb.q,pdb.p,pdb.p,pdb.s,pdb.s,pdb.q,pdb.u,pdb.p,pdb.u)(
            pdb.h,None,str(engine).encode(),b'EngineLocal',0x1C0000000,0,None,0))
        sigs=[[pdb.name(v) for v in pdb.fields(f) if pdb.name(v) and pdb.prop(v,10)!=None]
              for f in pdb.fields(pdb.typeid('FCollisionQueryParams')) if pdb.name(f)=='FCollisionQueryParams::FCollisionQueryParams']
        params=['this','InTraceTag','InStatId','bInTraceComplex','InIgnoreActor']
        assert params in sigs
        checks['Engine.FCollisionQueryParams']=params
    finally:
        pdb.base=original
    print('Native symbol, field, call and branch checks',len(checks),'directions',len(directions),flush=True)
    return directions,dict(module=pdb.dll.name,sha256=hashlib.sha256(pdb.dll.read_bytes()).hexdigest(),
                           pdbBytes=pdb.dll.with_suffix('.pdb').stat().st_size,checks=checks,
                           directionTable=hex(ptr),directions=directions)
def verify_assets(directions,native):
    catalog=read(work/'snap/catalog.json')
    for kind,fields in extra.items():
        group=bp.PLACEMENT_FIELDS.setdefault(kind,[])
        group.extend(k for k in fields if k not in group)
    lib=bp.Library(bp.DEFAULT_ROOT)
    extras=set(sum(extra.values(),[]))
    classes={}
    mismatches=[]
    for key,prev in catalog['classes'].items():
        lib.add(key,required=True)
        c=lib.classes.get(key,{})
        if not c: continue
        for name in ('flags','tag','snaps','extra'):
            if c.get(name)!=prev.get(name):mismatches.append((key,name))
        oldrules=prev.get('rules',{})
        if {k:v for k,v in c.get('rules',{}).items() if k not in extras}!={k:v for k,v in oldrules.items() if k not in extras}:
            mismatches.append((key,'rules'))
        classes[key]={k:v for k,v in c.get('rules',{}).items() if k in extras}
    print('Blueprints',lib.cdo_count,'classes',len(classes),'mismatch',len(mismatches),mismatches[:2],'errors',lib.errors[:2],flush=True)
    assert not mismatches and set(classes)==set(catalog['classes']) and not lib.errors
    for k,items in catalog['snaps'].items():
        assert items==lib.snapsets[k],k
    native['assets']={'cdo':lib.cdo_count,'classes':len(classes),'snaps':sum(map(len,catalog['snaps'].values())),
                      'overrides':dict(Counter(k for r in classes.values() for k in r))}
    native['definitions']={k:{f:v for f,v in row.items() if f in extras} for k,row in lib.rule_definitions.items() if set(row)&extras}
    print(native['assets'],flush=True)
    shapes.build(out)
    for file in ('shapes.json','origins.json'):
        assert read(out/file)==read(work/'collision'/file),file+' differs from current editor data'
    native['bodies']=read(out/'shapes.json')['stats']
    origins=read(out/'origins.json')['origins']
    native['profiles']=check_profiles(origins)
    # Each origin corresponds to one or more consecutive convex shapes. Do
    # not count a visual-only component as a verified blocking component.
    shapes_db=read(out/'shapes.json')
    for cls,profiles in native['profiles']['classes'].items():
        flags=[]
        for prop,origin in zip(profiles,origins[cls],strict=True):
            mode=prop.get('enabled')
            reliable=mode in ('QueryAndPhysics','QueryOnly') and prop.get('profile') in ('BlockAllDynamic','BlockAll')
            flags.extend(([1] if reliable else [0] if mode=='NoCollision' else [2])*len(origin['types']))
        assert len(flags)==len(shapes_db['models'][shapes_db['classes'][cls]]['parts'])
        if any(x!=1 for x in flags):classes[cls]['componentPolicy']=flags
    write(out/'devkit-verified.json',native)
    write(here/'placement.json',{'directions':directions,'classes':classes})

def check_profiles(origins):
    """Read component collision modes and project trace policy independently of hull extraction."""
    from functools import lru_cache
    key='DefaultShapeComplexity='
    lines=(bp.DEFAULT_ROOT.parent/'Config/DefaultEngine.ini').read_text(encoding='utf-8-sig').splitlines()
    default=next(line.strip()[len(key):] for line in lines if line.startswith(key))
    assert default=='CTF_UseSimpleAsComplex'
    def enum(asset,name,lo,hi):
        start=asset.field(name,'ByteProperty',lo,hi)
        if start<0:return None
        modern=bp.i32(asset.data,start+16)==1
        assert bp.i32(asset.data,start+(44 if modern else 16))==8,(name,start,asset.data[start:start+56].hex())
        text=asset.read_name(start+(49 if modern else 33))
        assert text.startswith(('ECollisionEnabled::','ECollisionTraceFlag::','CTF_')),text
        return text.split('::')[-1]
    @lru_cache(None)
    def mesh_flag(m):
        mesh=shapes.asset(m)
        flag=enum(mesh,'CollisionTraceFlag',mesh.header_size,len(mesh.data))
        return default if not flag or flag=='CTF_UseDefault' else flag
    @lru_cache(None)
    def component_profile(path):
        if not path.startswith('/Game/'):return {}
        a=shapes.asset(path)
        result={k:dict(v) for k,v in component_profile(bp.metadata(a.data,'ParentClass')).items()}
        for _,name,kind,_,lo,hi in shapes.exports(a):
            if kind!='StaticMeshComponent':continue
            c=result.setdefault(name,{})
            for field,value in [('profile',a.parse('CollisionProfileName','Name',lo,hi)),
                                ('enabled',enum(a,'CollisionEnabled',lo,hi))]:
                if value:c[field]=value
        return result
    profiles={}
    for path,parts in origins.items():
        conf=component_profile(path)
        profiles[path]=[{**conf.get(p['component'],{}),'component':p['component'],'trace':mesh_flag(p['mesh']),
                         'mesh':p['mesh']} for p in parts]
    print('Component profiles',len(profiles),'query types',dict(Counter(p['trace'] for v in profiles.values() for p in v)),flush=True)
    return {'default':default,'classes':profiles}
if __name__=='__main__':
    out.mkdir(parents=True,exist_ok=True)
    try:verify_assets(*check_dll())
    finally:pdb.proc('SymCleanup',pdb.b,pdb.p)(pdb.h)
