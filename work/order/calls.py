"""Offline call sites for template entry ordering in the installed DevKit."""
from read import *
import json
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'native/deps'))
import pefile, capstone
pe=pefile.PE(str(dll),fast_load=True)
sec=pe.sections[0]
content=sec.get_data()
names={int(k):v for k,v in json.loads(pathlib.Path(__file__).with_name('symbols.json').read_text()).items()}
for key in sys.argv[1:]:
 for start,(n,sz) in names.items():
  if n!='APrimalStructureTemplate::'+key:continue
  for off in re.finditer(b'\xe8',content):
   a=off.start()
   if a+5>len(content) or a+5+sec.VirtualAddress+struct.unpack_from('<i',content,a+1)[0]!=start:continue
   addr=a+sec.VirtualAddress
   print(key,hex(addr),sym(addr)[:2])
