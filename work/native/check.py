"""Local, offline inspection of DevKit placement predicates only. No process attachment."""
import sys,json
from symbols import dll
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/'deps'))
import capstone,pefile
pe=pefile.PE(str(dll),fast_load=True)
names={int(k):v for k,v in json.loads(Path(__file__).with_name('symbols.json').read_text()).items() if v[0].startswith('APrimalStructure::')}
cs=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64)
def show(key,calls=False):
 for addr,(n,sz) in sorted(names.items()):
    if key==n.split('::')[-1]:
        print(n,sz)
        for i in cs.disasm(pe.get_data(addr,sz),addr):
            if i.mnemonic=='call' and i.op_str.startswith('0x') and int(i.op_str,16) in names:
                print('%04x'%(i.address-addr),names[int(i.op_str,16)][0])
            elif not calls: print('%04x'%(i.address-addr),i.mnemonic,i.op_str)
for arg in sys.argv[1:]:show(arg.rstrip('*'),arg.endswith('*'))
if len(sys.argv)==1:print('\n'.join('%4d %s'%(sz,n[18:]) for i,(n,sz) in sorted(names.items()) if sz>150 and 'BP' not in n))
