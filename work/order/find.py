"""Read the installed editor's public debug symbols, without loading its code."""
import ctypes as c, json, pathlib, re
dll=pathlib.Path('C:/ADK101/Engine/Binaries/Win64/ShooterGameEditor-ShooterGame.dll')
d=c.WinDLL('dbghelp',use_last_error=True)
u=c.c_uint32; q=c.c_uint64; b=c.c_int32; p=c.c_void_p; s=c.c_char_p
class Info(c.Structure):
    _fields_=[('sizeof',u),('type',u),('reserved',q*2),('index',u),('size',u),('base',q),('flags',u),('value',q),('address',q),('reg',u),('scope',u),('tag',u),('length',u),('mx',u),('name',c.c_char)]
callback=c.WINFUNCTYPE(b,c.POINTER(Info),u,p)
def proc(name,ret,*args):
    f=getattr(d,name);f.argtypes=args;f.restype=ret
    return f
def check(x):
    if not x: raise c.WinError(c.get_last_error())
    return x
def collect():
    h=123456
    proc('SymSetOptions',u,u)(0x40010|0x200|2)
    check(proc('SymInitialize',b,p,s,b)(h,str(dll.parent).encode(),0))
    base=check(proc('SymLoadModuleEx',q,p,p,s,s,q,u,p,u)(h,None,str(dll).encode(),b'Mod',0x180000000,0,None,0))
    found={}
    @callback
    def visit(ptr,size,ctx):
        i=ptr.contents
        if i.tag in (5,10) and i.address>=base:
            name=c.string_at(c.addressof(i)+Info.name.offset,i.length).decode('utf8','replace')
            if (re.search(r'Structur\w*Template|Template\w*Structur|BuildingTemplate|TemplateHammer|AutoBuild|BuildTemplate|AutoPlace|Structure.*Clipboard',name,re.I) and len(name)<460 and not any(x in name for x in ['?','Z_Construct','::StaticClass'])):
                found[i.address-base]=[name,i.size]
        return 1
    check(proc('SymEnumSymbols',b,p,q,s,callback,p)(h,base,b'*',visit,None))
    proc('SymCleanup',b,p)(h)
    pathlib.Path(__file__).with_name('symbols.json').write_text(json.dumps(found),'utf8')
    print(len(found))
    for addr,(name,size) in found.items():
        if not any(x in name for x in ('<','exec','::operator')): print(hex(addr),size,name)
if __name__=='__main__':collect()
