"""Check the exact local 101.4 editor observations and fail on version drift.
Reads PE data and its matching PDB via DbgHelp. Does not execute engine code,
modify the DevKit or connect to a game. No instruction listings are exported.
"""
from pathlib import Path
import hashlib, json, struct, sys, re
sys.dont_write_bytecode=True
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here.parent/n) for n in ("support","native","native/deps")]
import capstone, pefile
from read import h, dll, sym, base, proc, check, fields, name, prop, typeid, p, q, s, b, u, info, Info, c

result={"editor":"101.4.350.866339","fields":{},"methods":[],"modules":{}}
cs=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64)

def verify(cls,values):
    actual={name(t):(prop(t,10),prop(t,14)) for t in fields(typeid(cls)) if name(t) in values}
    for key,want in values.items():
        offset,bit=actual[key]
        assert (offset,bit)==want if isinstance(want,tuple) else offset==want,(cls,key,actual[key],want)
    result["fields"][cls]=actual

verify("FPlacementData",{"TemplateStructure":0x80,"TemplateIndex":0x9c,"bSnapped":(0xa0,0)})
verify("APrimalStructure",{"PlacementHitLocOffset":0xd30,"PlacementEncroachmentCheckOffset":0xd48,
       "PlacementEncroachmentBoxExtent":0xd60,"PlacementTraceScale":0xd78,"GroundEncroachmentCheckLocationOffset":0xdc0,
       "PlacementFloorCheckZExtentUp":0xf34,"PlacementFloorCheckZExtent":0xf44,"bIsFoundation":(0xfa9,7)})
verify("FPrimalStructureSparseClassData",{"bForcePlacingOnGround":(0x774,3),"bTakeAnythingAsGround":(0x774,4),
       "bUseLenientWorldGeoObstructionCheck":(0x777,1),"bSnapRequiresPlacementOnGround":(0x778,4),
       "bOnlyFoundationIfSnappedToFoundation":(0x778,6),"bFoundationRequiresGroundTrace":(0x778,7),
       "bPlacingOnGroundRequiresNoStructure":(0x779,0),"bAllowInRegularStructurePreventionZones":(0x77b,1)})
verify("APrimalWorldSettings",{"bOverrideLongitudeAndLatitude":0x2042,"LongitudeScale":0x2044,
       "LatitudeScale":0x2054,"LongitudeOrigin":0x2058,"LatitudeOrigin":0x205c,
       "bDisableStructureObstructedByWorldGeometryCheck":0x24a4})
verify("AShooterGameState",{"bIsDediServer":0x812,"bServerPVE":0x818,"bIgnoreStructuresPreventionVolumes":0xf30})
verify("AStructurePreventionZoneVolume",{"bOnlyPreventInPvE":(0x6f8,0),"bOnlyPreventInDedicated":(0x6f8,1),
       "bPreventAllStructures":(0x6f8,2),"bDisabled":(0x6f8,3),"bStructurePreventionOnly":(0x710,4),
       "bForceOnGenesis":(0x710,7),"bIsMissionZone":(0x710,8),"OnlyAllowTeamToBuild":0x738})

def module(mod):
    global pe, handle, tag, load
    tag=mod
    file=dll.with_name("ShooterGameEditor-"+mod+".dll")
    if mod=="ShooterGame":
        handle,load=h,base
    else:
        handle=123457 if mod=="Chaos" else 123458
        check(proc("SymInitialize",b,p,s,b)(handle,str(file.parent).encode(),0))
        load=check(proc("SymLoadModuleEx",q,p,p,s,s,q,u,p,u)(handle,None,str(file).encode(),b"Mod",0x180000000,0,None,0))
    pe=pefile.PE(str(file),fast_load=True)
    with file.open("rb") as f:sha=hashlib.file_digest(f,"sha256").hexdigest()
    result["modules"][mod]={"file":file.name,"sha256":sha}

def label(addr):
    buf,obj=info()
    displ=q()
    check(proc("SymFromAddr",b,p,q,c.POINTER(q),p)(handle,load+addr,c.byref(displ),buf))
    name=c.string_at(c.addressof(obj)+Info.name.offset,obj.length).decode("utf8","replace")
    return name,displ.value

def method(key,addr,ops):
    n,off=label(addr)
    assert key in n and off==0,(n,off,key)
    for k,test in ops.items():
        i=next(cs.disasm(pe.get_data(addr+k,16),addr+k,count=1))
        op=i.op_str
        if isinstance(test,float):
            assert '[rip + ' in op
            dest=i.address+i.size+int(op.split('[rip + ')[1].split(']')[0],16)
            fmt="<d" if i.mnemonic.endswith("sd") else "<f"
            assert struct.unpack_from(fmt,pe.get_data(dest,8))[0]==test
        elif test.startswith("@"):
            assert i.mnemonic=="call" and test[1:] in label(int(op,16))[0]
        else:
            assert test in i.mnemonic+" "+op,(key,hex(k),i.mnemonic,op,test)
    result["methods"].append({"module":tag,"symbol":n,"rva":hex(addr),"observations":list(map(hex,ops))})

# Resolve collision channels from the DevKit's actual enum, then its project
# profile. MappingIndex in the ini is a different numbering scheme.
from read import checked
def enum_values(key):
    values={}
    for item in fields(typeid(key)):
        data=c.create_string_buffer(32)
        if checked(h,base,item,11,data):
            values[name(item)]=struct.unpack_from('<i',data.raw,8)[0]
    return values

numbers=enum_values("ECollisionChannel")
config=dll.parents[3]/"Projects"/"ShooterGame"/"Config"/"DefaultEngine.ini"
lines=config.read_text("utf-8-sig").splitlines()
named={}
for line in lines:
    m=re.match(r'\+DefaultChannelResponses=\(Channel=(ECC_GameTraceChannel\d+),.*Name="(.*?)"',line)
    if m:named[numbers[m[1]]]=m[2]
result["channels"]={i:named[i] for i in (8,14,16,31)}
assert result["channels"]=={8:"StructureFloor",14:"WorldGeometry",16:"GroundTrace",31:"TerrainTrace"}
result["profiles"]={}
for profile in ("Ground","GroundTerrain","BlockAllExceptIK"):
    line=next(t for t in lines if t.startswith('+Profiles=(Name="'+profile+'",'))
    result["profiles"][profile]=[key for key in result["channels"].values() if ('(Channel="'+key+'")') in line]
assert all("StructureFloor" in result["profiles"][n] for n in ["Ground","GroundTerrain"])
assert "StructureFloor" not in result["profiles"]["BlockAllExceptIK"]
module("ShooterGame")
method("CanBuildTemplateEntry",0x181a0c0,{0x630:"0x80]",0xa62:"0x13c0]"})
method("APrimalStructure::APrimalStructure",0x1701160,{0xe87:"0xf44], 0x42200000"})
method("FPrimalStructureSparseClassData::",0x17021d0,{0x7dd:"xor eax, eax",0x7df:"or al, 8",0x7e1:"0x774]"})
method("IsAllowedToBuild",0x173eee0,{0x431:"0xa0], 1",0x43f:"0xfa9]",0x458:"0x779], 1",0x471:"0x778], 0x10",
       0x481:"@OverrideForcePlacingOnGround",0x49a:"0x778], 0x40",0x4b3:"0x778]",0x4fc:"0xf44]",0x548:"0xf34]",
       0x58b:"0x28], 8",0x5b7:"@MultiTraceSingle",0xa64:"@GetPlacingGroundLocation",0x430b:"@IsObstructedByTerrainOrWorldGeo"})
method("GetPlacingGroundLocation",0x172ef20,{0x1fe9:"0x774], 0x10",0x2034:"@CheckForAnyGround",0x2370:20.,
       0x23d8:"eax, 8",0x23f3:600.,0x243a:"@MultiTraceSingle",0x2a54:1.,0x2b51:"0x80], 0",0x2b59:"jne 0x1731cc7",
       0x2dd7:"0xd40]",0x2de3:"addss",0x2df2:"0xf34]",0x2e10:"0xf44]",0x3aca:.75,0x3add:"0x80]"})
method("FinalStructurePlacement",0x171eec0,{0x1251:36.,0x1259:50.,0x166c:"0xf44]",0x1675:"xmm0, xmm7",
       0x16a8:"0xf34]",0x16b1:"xmm0, xmm13",0x170e:"@MultiTraceSingle",0x1a7c:"0xf44]",0x1b1a:"@MultiTraceSingle"})
method("IsObstructedByTerrainOrWorldGeo",0x17462d0,{0x163:"@IsPointAllowed",0x4d4:"0x24a4]",0x61c:"0x777], 2",
       0x810:"0x20], 0xe",0xff6:"0x1b"})
values=struct.unpack("<81d",pe.get_data(0x335d4d0,648))
assert set(values)=={0.,1.,-1.} and len(set(zip(*[iter(values)]*3)))==27
method("IsPointAllowed",0x1579020,{0x71:"0xf30]",0xa5:"0x3e34]"})
method("IsPointAllowed",0x1577f10,{0x444:"0x6f8]",0x450:"0x710], 0x10",0x469:"0x3ec1]",0x476:"0x710], 0x80",0x499:"0x818]",0x594:"0x738]"})
method("CalculateGPSCoordinates",0x10953d0,{0x92:"0x2042]",0x9b:"0x205c]",0xa3:"0x2054]",0xbe:"0x2058]",0xcd:"0x2044]",0xe8:"0x270f"})
method("WorldToLatitudeLongitude",0xaf2420,{0x7d:"0x205c]",0x99:"0x2054]",0xd6:"0x2058]",0xef:"0x2044]"})
module("Landscape")
method("GenerateCollisionData",0xe1b90,{0x128:"0x1f0]",0x147:"seta",0x29a:"@GenerateCollisionData"})
method("GenerateCollisionData",0xbbd30,{0xa2:"cmovne",0xba:"imul",0xbe:"add"})
module("Chaos")
method("BuildGeomData<unsigned short",0xfc0490,{0x145:"0x8000",0x28a:65535.,0x311:"0x8000",0x32d:"0x80]",0x335:"cvttsd2si",0x374:"r12w"})
method("FHeightField::GetHeightAt",0x1032ff0,{0x14:"0xfdd3f0"})
method("Height",0xfdd3f0,{0x166:"movzx",0x1dd:"movzx",0x247:"movzx",0x2db:"movzx",0x331:"comisd xmm10, xmm9",
       0x33d:"jbe",0x34c:"mulsd xmm6, xmm11",0x40f:"mulsd xmm6, xmm7",0x4ef:"addsd"})
for key in (123456,123457,123458):proc("SymCleanup",b,p)(key)
(here/"proof.json").write_text(json.dumps(result,indent=2),"utf8")
print(len(result["methods"]),"methods",sum(len(v) for v in result["fields"].values()),"fields",sum(len(r["observations"]) for r in result["methods"]),"locations")

