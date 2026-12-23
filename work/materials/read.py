"""Read local, uncooked ASA material instance overrides and their parent chain."""
import sys, functools, struct, json, collections, os
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'snap'))
from catalog import Asset,path_to_asset,DEFAULT_ROOT,i32
ROOT=Path(os.getenv('ARK_CONTENT',DEFAULT_ROOT))
TEK='/Game/PrimalEarth/Structures/TekTier/Textures/MI_Tek_'
def old_mic(path):
    """UE4-era Tek door overrides still referenced by current ASA packages."""
    b=path_to_asset(ROOT,path).read_bytes()
    assert i32(b,4)==-3 and i32(b,20)==0 and b[32:37]==b'None\0'
    n,pos=struct.unpack_from('<ii',b,41);names=[]
    for _ in range(n):
        ln=i32(b,pos)
        assert 0<ln<4096
        names.append(b[pos+4:pos+ln+3].decode('ascii'));pos+=ln+4
    key=lambda s:struct.pack('<ii',names.index(s),0)
    prefix=key('ParameterName')+key('NameProperty')+struct.pack('<ii',8,0)
    i=i32(b,24);d={}
    while (i:=b.find(prefix,i))>=0:
        k=names[i32(b,i+24)]
        i+=32
        if b[i:i+8]!=key('ParameterValue'):continue
        if names[i32(b,i+8)]=='FloatProperty' and i32(b,i+16)==4:
            d[k]=round(struct.unpack_from('<f',b,i+24)[0],7)
        elif names[i32(b,i+8)]=='StructProperty' and i32(b,i+16)==16 and names[i32(b,i+24)]=='LinearColor':
            d[k]=[round(f,7) for f in struct.unpack_from('<4f',b,i+32)]
    return d

def asset(path):
    return Asset(path_to_asset(ROOT,path).read_bytes().replace(b'/Temp/Untitled',b'/Game/Untitled',1))
def parameters(a):
    b=a.data
    start=a.header_size
    params={}
    while (i:=a.field('ParameterInfo','StructProperty',start))>=0:
        start=i+49
        sz=i32(b,i+44 if i32(b,i+16)==1 else i+16)
        j=start+sz
        k=a.parse('Name','Name',start,j)
        if not k or j>=len(b)-20: continue
        label=a.read_name(j)
        if label not in ('ParameterValue','Value'):continue
        t=a.read_name(j+8)
        if t=='FloatProperty':v=round(struct.unpack_from('<f',b,j+25)[0],7)
        elif t=='ObjectProperty':v=(a.object_ref(i32(b,j+25)) or '').split('.')[0]
        elif t=='StructProperty' and a.read_name(j+20 if i32(b,j+16)==1 else j+24)=='LinearColor':
            v=[round(x,7) for x in struct.unpack_from('<4f',b,j+49)]
        elif t=='BoolProperty':v=bool(b[j+24]&17)
        else:continue
        params[k]=v
    return params

@functools.cache
def chain(path):
    a=asset(path)
    parent=(a.parse('Parent','Object') or '').split('.')[0]
    try: pp,parameters0=chain(parent) if parent.startswith('/Game/') and parent!=path else ([],{})
    except (ValueError,AssertionError,OSError,IndexError,struct.error): pp,parameters0=([parent],{})
    return [path]+pp,{**parameters0,**parameters(a)}

if __name__=='__main__':
    for path in sys.argv[1:] or [TEK+'WallSquare',TEK+'Glass',TEK+'FloorSquare']:
        paths,pr=chain(path)
        print(*paths,sep='\n')
        print(json.dumps(pr,ensure_ascii=False,indent=None))
