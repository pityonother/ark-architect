"""Read only DevKit structure support symbols/types. DevKit itself is never run."""
import sys,re,struct,pathlib
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'native'))
from symbols import proc,check,dll,Info,c,p,s,b,u,q
h=123456
proc('SymSetOptions',u,u)(0x40010|0x200|2)
check(proc('SymInitialize',b,p,s,b)(h,str(dll.parent).encode(),0))
base=check(proc('SymLoadModuleEx',q,p,p,s,s,q,u,p,u)(h,None,str(dll).encode(),b'Mod',0x180000000,0,None,0))
checked=proc('SymGetTypeInfo',b,p,q,u,u,p)
def prop(typeid,kind,ctype=u):
 v=ctype()
 if not typeid or not checked(h,base,typeid,kind,c.byref(v)):return None
 return v.value
def name(t):return prop(t,1,c.c_wchar_p) or ''
def info():
 buf=c.create_string_buffer(c.sizeof(Info)+1024)
 obj=Info.from_buffer(buf);obj.sizeof=c.sizeof(Info);obj.mx=1024
 return buf,obj
def sym(addr):
 buf,obj=info()
 disp=q()
 if not proc('SymFromAddr',b,p,q,c.POINTER(q),p)(h,base+addr,c.byref(disp),buf): return None
 return c.string_at(c.addressof(obj)+Info.name.offset,obj.length).decode(errors='replace'),obj.size,obj.type
def fields(t):
 n=prop(t,13)
 if not n:return
 a=(u*(n+2))();a[0]=n
 check(checked(h,base,t,7,a))
 yield from a[2:]
def typeid(cls):
 buf,obj=info()
 if not proc('SymGetTypeFromName',b,p,q,s,p)(h,base,cls.encode(),buf): raise ValueError(cls)
 return obj.type
def display(cls,pattern):
 for fid in fields(typeid(cls)):
  label=name(fid)
  if not re.search(pattern,label,re.I):continue
  offset=prop(fid,10)
  bit=prop(fid,14)
  tp=prop(fid,4)
  print('0x%03x'%(offset or 0),str(bit if bit!=None else '-').rjust(2),label,name(tp),tp)
def asm(key,lo=0,hi=65535):
 argv=sys.argv;sys.argv=['_','_']
 import check as reader
 sys.argv=argv
 from check import cs,pe,names
 pe.parse_data_directories(directories=[1])
 table={i.address-pe.OPTIONAL_HEADER.ImageBase:i.name for m in pe.DIRECTORY_ENTRY_IMPORT for i in m.imports}
 if key.startswith('0x'):
  rva=int(key,16)
  label,sz,_=sym(rva)
  if 'Template' not in label:raise ValueError(key)
  names={rva:(label,sz)}
 else:
  import json
  names={int(k):v for k,v in json.loads(pathlib.Path(__file__).with_name('symbols.json').read_text()).items()}
 for start,(n,sz) in names.items():
  if not key.startswith('0x') and n!='APrimalStructureTemplate::'+key:continue
  print(key,hex(start),sz)
  for i in cs.disasm(pe.get_data(start,sz),start):
   if not lo<=i.address-start<=hi:continue
   op=i.op_str
   if i.mnemonic.startswith('j') and op.startswith('0x'): op='+'+hex(int(op,16)-start)
   if i.mnemonic=='call' and op.startswith('0x'): op=(sym(int(op,16)) or [op])[0]
   if '[rip + ' in op:
    x=i.address+i.size+int(op.split('[rip + ')[1].split(']')[0],16)
    if x in table:op=(table[x] or b'?').decode(errors='replace').split('@@')[0]
    elif i.mnemonic.endswith(('sd','ss')) and len(pe.get_data(x,8))>=8:
     op+=' = '+str(struct.unpack_from('<d' if i.mnemonic.endswith('sd') else '<f',pe.get_data(x,8))[0])
   print('%04x'%(i.address-start),i.mnemonic,op)
if __name__=='__main__':
 if sys.argv[1]=='asm':asm(sys.argv[2],*[int(k,16) for k in sys.argv[3:]])
 else:display(*sys.argv[1:])
 proc('SymCleanup',b,p)(h)
