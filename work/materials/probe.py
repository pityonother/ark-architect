from read import *
sys.path.insert(0,str(here.parent))
from texture.decode import decode
from PIL import Image
import numpy as np
def show(p):
    print(p)
    ch,pr=chain(p)
    canvas=Image.new('RGB',(250*5,250*5))
    for i,k in enumerate(['Colorization','CCOT','Wear','Surface_Normal','Diffuse']):
        if k not in pr:continue
        img=decode(pr[k])
        print(k,img.size,img.getextrema(),collections.Counter(list(img.resize((70,70),0).getdata())).most_common(6))
        for j,chan in enumerate([img.convert('RGB'),*img.split()]):canvas.paste(chan.resize((250,250)),(j*250,i*250))
    canvas.crop((0,0,1250,1000)).save(here/(p.split('/')[-1]+'.png'))
for name in ['WallSquare','FloorSquare','DoorWall_Hex']:
    try: show(TEK+name)
    except Exception as e:print(e)
