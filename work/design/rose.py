"""Roseraie. A two-part garden approach and original conservatory in ASA hammer units."""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
def read(f):
    return json.loads((ROOT/f).read_text('utf-8-sig'))

CAT = read('snap/catalog.json')['classes']
LIB = read('output/skins/index/all-catalog.json')
PATH = {k.split('.')[-1][:-2]:k for k in CAT}
LOOK = {(a['s'], a['tag'], a['n']):a for a in LIB['looks'] if a['parts']}
for size in ('Small','Medium','Large'):
    cls = 'StructureBP_DecorBox_'+size
    PATH[cls] = '/Game/PrimalEarth/Structures/DecorBox/'+cls+'.'+cls+'_C'
DELUXE, GARDEN = 342,346
assert LIB['sets'][GARDEN]['id']==1375642 and LIB['sets'][GARDEN]['cid']==48119

def skin(row, tag, key):
    group, n = key if type(key) is tuple else (DELUXE, key)
    assert (group,tag,n) in LOOK, (group,tag,n)
    s = LIB['sets'][group]
    row.update(skin=s['skin'], skinId=s['id'], skinVariant=s['cid'])
    if n:
        row['skinData']['stringParams']=['VRT^'+str(n)]

def bit(k,x,y,z,yaw=0,pitch=0,roll=0,look=None,paint=()):
    path = PATH[k]
    row = dict(structure=path, loc=dict(x=x,y=y,z=z),rot=dict(pitch=pitch,yaw=yaw,roll=roll),
               bIsFlipped=False,variant='None',skin='None',skinId=0,skinVariant=0,
               skinData=dict(floatParams=[],stringParams=[],objectParams=[],nameParams=[]),
               colors=list(paint),containerName='',miscEntryData='')
    if look is not None:
        tag = CAT[path]['tag'] if path in CAT else k.replace('StructureBP_','')
        skin(row, tag, look)
    return row

def rose(n,x,y,z=50,yaw=0,pitch=90,roll=0):
    dyes={75:[97,0,0,0,0,0],80:[97,108,0,0,0,0]}
    return bit('StructureBP_DecorBox_Small',x,y,z,yaw,pitch,roll,
               look=(GARDEN,n),paint=dyes.get(n,[]))

def tmpl(name,rows):
    return dict(dataVersion=1,name=name,creator='ARK Architect',
                description='玫瑰花廊与玻璃花房 · 分段共用入口前地面原点，方向指向主楼。外观使用 Deluxe Dreamhouse。',
                miscData='',snapOverrides=[],entries=rows)

def gallery(n=7):
    paths,flowers = [],[]
    for i in range(1,2*n+2):
        x=i*300
        for y in (0,-300,300):
            paths.append(bit('Floor_Stone',x,y,0,look=32,paint=[0,115,104,0,0,104]))
        for side in (-1,1):
            if i!=2*n-1:
                paths.append(bit('Railing_Wood',x,450*side,100,90*side,look=8))
    for j in range(1,n+1):
        x=600*j
        for s in (-1,1):
            y=s*300
            for z in [200,500]:
                paths.append(bit('Pillar_Stone',x,y,z,look=(GARDEN,4)))
            paths.append(bit('Pillar_Flat_Stone',x,150*s,650,look=(GARDEN,4)))
            flowers.append(rose(39,x-86,y,50,j*23*s))
            for dx,angle in ((-30,180),(30,0)):
                for i,z in enumerate([196,438]):
                    flowers.append(rose(42,x+dx,y,z,angle,0,(i*2-1)*s*6))
                flowers.append(rose(45,x+dx,y,598,angle,0,s*28*(1 if dx>0 else -1)))
                flowers.append(rose(42,x+dx,125*s,650,angle,0,90))
            flowers.append(rose(39,x,225*s,620,j*17,-90))
            if j==n:
                continue
            if j%2==1:
                flowers.append(rose(75,x-300,288*s,50,90*s))
            else:
                flowers.append(rose(80,x-300,349*s,50,90*s))
    return paths,flowers

# Grid cell (0,0) is the ivory centre stone of the first landing.
# The common origin lies on the middle of its outward-facing edge.
STONE = [111,104,98,111,104,115]
CREAM = [115,105,105,115,106,115]
BRASS = [110,112,99,113,98,111]
SHALE = [124,98,99,124,110,98]
SILL = [97,111,98,112,99,104]
FLOOR = [0,115,104,0,0,104]
HOUSE_NAME = '绯蔷宫 · 玫瑰花走廊'
PARTS = ['白石双翼与水晶花房','七重玫瑰拱廊与庭园']

def px(i):
    return 150+300*i

def py(j):
    return 300*j

def hz(h):
    return 50+300*h

class House:
    def __init__(self):
        self.rows = []
        self.zones = []
        self.group = ''
    def put(self,k,i,j,h=0,yaw=0,look=None,paint=()):
        self.zones.append(self.group)
        self.rows.append(bit(k,px(i),py(j),hz(h),yaw,look=look,paint=paint))

    def plinth(self):
        self.group = '庭院与首层地面'
        cells={(i,j)for i in range(14) for j in range(-10,11)
               if (i or abs(j)<=5) and (i!=13 or abs(j)<=8)}
        self.cells=cells
        for i,j in sorted(cells,key=lambda p:(p[0]+abs(p[1]),p[0],p[1])):
            a=abs(j)
            if 4<=i<=12 and a<=2:
                skin_id=16 if not j and i in (6,8,10) else 10
                paint=[115,104,98,111,105,109]
            elif 6<=i<=11 and 3<=a<=9 or 2<=i<=5 and 6<=a<=9:
                skin_id=8
                paint=[108,109,107,114,110,111]
            elif (i<=3 and a in (3,4) or a==5 and i in (2,3,4)):
                skin_id=(GARDEN,1)
                paint=[]
            else:
                skin_id=32
                paint=FLOOR
            self.rows.append(bit('Floor_Stone',px(i),py(j),0,look=skin_id,paint=paint))
            self.zones.append(self.group)
        for i,j in sorted(cells):
            for u,v,yaw in [(-1,0,180),(1,0,0),(0,-1,-90),(0,1,90)]:
                if (i+u,j+v) in cells:continue
                if u and (i==0 or i==13) and abs(j)<=1:continue
                if u==-1 and (i==0 and abs(j) in (3,4) or i==1 and 6<=abs(j)<=8):continue
                if v and i==0 and abs(j)==5:continue
                if v and i in (8,9) and abs(j)==10:continue
                self.rail(i+u*.5,j+v*.5,0,yaw,3)

    def rail(self,i,j,h,yaw,idx=3):
        self.put('Railing_Wood',i,j,h+1/6,yaw,idx,SILL if idx==3 else CREAM)

    def pillar(self,i,j,start,height,style=13):
        for h in range(start,start+height):
            self.put('Pillar_Stone',i,j,h+.5,0,style,CREAM)

    def facade(self,i,j,yaw,start,stop,pattern='light',doors=(),outside=True):
        for h in range(start,stop):
            if h in doors:
                self.put('BP_DoubleDoorframe_Stone',i,j,h+.5,yaw,12,CREAM)
                if outside:
                    self.put('BP_DoubleDoor_Stone',i,j,h+.5,yaw,20,BRASS)
                continue
            if pattern=='pier':
                lk=41 if h in (0,2,4)else 37
            elif pattern=='stone':
                lk=39
            elif pattern=='arch':
                lk=54 if h==stop-1 else 58
            elif pattern=='clear':
                lk=52
            elif pattern=='gallery':
                lk=55 if h==stop-1 else 59
            elif pattern=='entrance':
                lk=31 if h==1 else 54 if h==stop-1 else 58
            elif pattern=='tower':
                lk=54 if h%2 else 58
            else:
                lk=55 if h%2 else 59
            self.put('Wall_Stone',i,j,h+.5,yaw,(344,lk),STONE)

    def halls(self):
        self.group = '玻璃中殿'
        # Vault, 5 by 9. A double-height porch frames the centre.
        for i,yaw in [(3.5,180),(12.5,0)]:
            for j in range(-2,3):
                self.facade(i,j,yaw,0,6,'entrance' if not j else 'gallery'if abs(j)==1 else 'light',
                            (0,2)if i==3.5 and not j else (0,)if not j else ())
        for s in (-1,1):
            for i in range(4,13):
                if 6<=i<=11:
                    self.facade(i,s*2.5,90*s,0,4,'light',(0,2) if i in (7,10)else (),False)
                    self.facade(i,s*2.5,90*s,4,6,'light')
                else:
                    self.facade(i,s*2.5,90*s,0,6,'tower',(0,2) if i==4 else ())
        # Overlooking walkways. Leave a three-bay-wide open central nave.
        for i in range(4,13):
            for j in range(-2,3):
                if abs(j)==2 or i in (4,5,12):
                    self.put('Ceiling_Stone',i,j,2,0,9,CREAM)
                    if abs(j)==2 and 6<=i<=11:
                        self.rail(i,1.5 if j>0 else -1.5,2,-90 if j>0 else 90)
                    if abs(j)<2 and i in (5,12):
                        self.rail(i+.5 if i==5 else i-.5,j,2,0 if i==5 else 180)
        # Slightly recessed glass ridge and true greenhouse gable ends.
        self.group='采光天窗'
        for i in range(4,13):
            for j in (-2,-1,1,2):
                self.put('Greenhouse_Roof',i,j,8.5-abs(j),-90 if j>0 else 90)
            self.put('Greenhouse_Ceiling',i,0,8)
        for i,yaw in [(3.5,180),(12.5,0)]:
            for h in [6,7]:
                for j in range(h-8,9-h):
                    if abs(j)==8-h:
                        side='Left' if (j<0)==(yaw==180) else 'Right'
                        self.put('Greenhouse_Sloped_Wall_'+side,i,j+(.25 if j<0 else -.25),h+.5,yaw)
                    else:
                        self.put('Greenhouse_Wall',i,j,h+.5,yaw)
        self.group='前廊'
        for j in range(-2,3):
            for i in (2,3):
                self.put('Ceiling_Stone',i,j,2,0,9,CREAM)
            self.rail(1.5,j,2,180,6)
        for s in (-1,1):
            for j in (.5,2.5):
                self.pillar(1.5,s*j,0,2)
            for i in (2,3):
                self.rail(i,s*2.5,2,90*s,6)
            for i in (3.5,12.5):
                self.pillar(i,2.5*s,0,6,17)
            for i in (6.5,9.5):
                self.pillar(i,1.5*s,0,2)
            for i in (5.5,8.5,10.5):
                self.pillar(i,2.5*s,0,6,13)

    def hip(self,x1,x2,y1,y2,h,depth):
        # Two triangles per hip, with the actual quarter offsets of the ARK pivots.
        for k in range(depth):
            for i in range(x1+k,x2-k+1):
                for j in range(y1+k,y2-k+1):
                    a=-1 if i==x1+k else 1 if i==x2-k else 0
                    b=-1 if j==y1+k else 1 if j==y2-k else 0
                    if a and b:
                        left='Left' if a*b<0 else 'Right'
                        right='Right' if a*b<0 else 'Left'
                        self.put('StructureBP_Roof_Corner_'+left+'_Metal',i,j-b*.25,h+k+.5,0 if a<0 else 180,None,SHALE)
                        self.put('StructureBP_Roof_Corner_'+right+'_Metal',i-a*.25,j,h+k+.5,-90*b,None,SHALE)
                    elif a or b:
                        self.put('MetalRoof_SM',i,j,h+k+.5,-90*b if b else 0 if a<0 else 180,None,SHALE)
        for i in range(x1+depth,x2-depth+1):
            for j in range(y1+depth,y2-depth+1):
                self.put('Greenhouse_Ceiling',i,j,h+depth)

    def wing(self,s):
        self.group = '东翼' if s<0 else '西翼'
        for j in range(3,10):
            if j<6:
                self.facade(5.5,s*j,180,0,4,'light',(0,) if j==4 else ())
            self.facade(11.5,s*j,0,0,4,'light',(0,) if j==6 else ())
        for i in range(6,12):
            self.facade(i,s*9.5,s*90,0,4,'light',(0,) if i==8 else ())
        for i in range(6,12):
            for j in range(3,10):
                if i in (7,8) and j in (7,8):
                    self.put('BP_Ramp_Stone',i,s*j,.5+(i-7),0,8,CREAM)
                else:
                    self.put('Ceiling_Stone',i,s*j,2,0,8,STONE)
        for j in (6,7):
            for i in (6,7):
                self.put('BP_Ramp_Stone',i,s*j,9.5-i,180,8,CREAM)
        for i in (7.5,9.5):
            for j in (4.5,8.5):
                self.pillar(i,s*j,0,4)
        for j in (3.5,6.5,9.5):
            self.pillar(11.5,s*j,0,4)
        for i in (7.5,9.5):
            self.pillar(i,s*9.5,0,4)
        self.hip(6,11,*sorted([s*3,s*9]),4,1)
        self.group = '东塔' if s<0 else '西塔'
        for j in range(6,10):
            self.facade(1.5,j*s,180,0,6,'tower',(2,) if j==7 else ())
            self.facade(5.5,j*s,0,0,6,'light',(0,2,4) if j in (6,7) else (),False)
        for i in range(2,6):
            self.facade(i,s*9.5,90*s,0,6,'tower')
            self.facade(i,s*5.5,-90*s,0,6,'tower',(0,2) if i==4 else ())
        for i in range(2,6):
            for j in range(6,10):
                for h in (2,4):
                    self.put('Ceiling_Stone',i,s*j,h,0,10,CREAM)
        for i in (1.5,5.5):
            for j in (5.5,9.5):
                self.pillar(i,s*j,0,6,17)
        self.hip(2,5,*sorted([s*6,s*9]),6,2)

def body():
    house=House()
    house.plinth()
    house.halls()
    for s in (-1,1):
        house.wing(s)
    return house

def furnish(h):
    for s in (-1,1):
        h.group='观花台与连廊'
        for j in range(6,10):
            h.put('Ceiling_Stone',1,s*j,2,0,10,CREAM)
            h.rail(.5,s*j,2,180)
        for j in (5.5,9.5):
            h.rail(1,s*j,2,s*90 if j>6 else -s*90)
        for j in (5.5,7.5,9.5):
            h.pillar(.5,s*j,0,2,13)
            h.put('Pillar_Half_Stone',.5,s*j,2.25,0,40,BRASS)
        for j in (3,4,5):
            h.put('Ceiling_Stone',4,s*j,2,0,9,CREAM)
            h.rail(3.5,j*s,2,180)
            h.rail(4.5,j*s,2,0)
        for i in (3.5,4.5):
            h.pillar(i,4.5*s,0,2,13)
        h.group='角塔檐口'
        for i in (1.5,5.5):
            for j in range(6,10):
                h.put('Pillar_Flat_Stone',i,s*j,4,0,10,BRASS)
                h.put('Pillar_Flat_Stone',i,s*j,6,0,17,CREAM)
        for j in (5.5,9.5):
            for i in range(2,6):
                h.put('Pillar_Flat_Stone',i,s*j,4,90,10,BRASS)
                h.put('Pillar_Flat_Stone',i,s*j,6,90,17,CREAM)
        for j in (5.5,9.5):
            for i in (1.5,5.5):
                h.put('Pillar_Half_Stone',i,j*s,6.25,180,42,BRASS)
        # The rear wing has a genuine crafting room, separate from the glass nave.
        h.group='制造和储藏'
        h.put('StorageBox_Fabricator',10.8,4*s,1/30,0,(348,1))
        h.put('StorageBox_AnvilBench',11,8*s,1/30,0,(348,1))
        for j in (4,5,7,8):
            h.put('StorageBox_Huge',10.88,s*j,2+1/30,0,(348,2))
        for j in (4,5):
            h.put('StorageBox_Large',6,s*j,1/30,180,(348,2))
        h.group='塔楼起居'
        for i in [2.4,4.65]:
            h.put('SimpleBed',i,8.8*s,4+1/30,90*s,(348,2))
        for i,j in [(3,7.5),(4,7.5)]:
            h.put('WoodTable',i,s*j,1/30,90,(348,2))
            for k in (-1,1):
                h.put('StructureBP_WoodChair',i,s*(j+.65*k),1/30,-90*s*k,(348,1))
        for i in (2.5,4.5):
            h.put('StructureBP_WoodBench',i,8*s,2+1/30,0 if i<3 else 180,(348,1))
        h.group='拱门花带'
        for j in (6,8,9):
            h.rows.append(rose(39,px(.7),py(s*j),hz(2),s*30))
            h.zones.append(h.group)
        for j in (1,2):
            h.rows.append(rose(39,px(1.82),py(s*j),hz(2),s*18))
            h.zones.append(h.group)
        for i in (2,4):
            for j in (6,9):
                h.rows.append(rose(54,px(i),py(j*s),hz(0),s*90))
                h.zones.append(h.group)
        for i in (5,10,12):
            h.rows.append(rose(61,px(i),py(s*1.91),hz(0),s*23))
            h.zones.append(h.group)
        for i in (6,9,11):
            h.rows.append(rose(51,px(i),py(s*1.8),hz(2),s*90))
            h.zones.append(h.group)
        for i in (1.5,3.5):
            for z in (178,422):
                h.rows.append(rose(42,px(i)-30,py(s*2.5),z,180,0))
                h.zones.append(h.group)
        for i in (2,3):
            h.rows.append(rose(39,px(i),py(s*3.35)))
            h.zones.append(h.group)
            h.rows.append(rose(22,px(i),py(s*4.15)))
            h.zones.append(h.group)
        for i in (0,12.8):
            h.rows.append(rose(75,px(i),py(1.9*s),50,s*90))
            h.zones.append(h.group)
        for j in (6.5,8.5):
            for z in (180,429):
                h.rows.append(rose(42,px(1.5)-14,py(j*s),z,180,0))
                h.zones.append(h.group)
    h.group='花房吊灯'
    for i in (5,8,11):
        h.rows.append(bit('StructureBP_DecorBox_Small',px(i),0,hz(8)-5,0,-90,look=(348,1)))
        h.zones.append(h.group)
    for i in (5,8,11):
        for s in (-1,1):
            h.rows.append(bit('StructureBP_DecorBox_Small',px(i),py(2*s),hz(2)-5,0,-90,look=(348,13)))
            h.zones.append(h.group)


def gardens():
    h=House()
    path,decor=gallery(7)
    for a in path+decor:
        a['loc']['x']-=4650
    path.sort(key=lambda e:e['loc']!=dict(x=-150,y=0,z=0))
    h.rows=path+decor
    h.zones=['花道与七座拱架']*len(path)+['玫瑰、长椅与铸铁灯']*len(decor)
    def plant(n,i,j,yaw=0):
        h.rows.append(rose(n,px(i),py(j),50,yaw))
        h.zones.append(h.group)
    for s in (-1,1):
        h.group='东庭' if s<0 else '西庭'
        for i in range(-6,0):
            for j in range(2,9):
                if i==-6 and j in (2,8):continue
                grass=i in (-5,-4,-2,-1) and j in (3,4,6,7)
                walk=i==-3 or j==5
                a=bit('Floor_Stone',px(i),py(j*s),0,look=(GARDEN,1) if grass else 16 if walk else 32,
                      paint=() if grass else STONE if walk else FLOOR)
                h.rows.append(a)
                h.zones.append(h.group)
        for j in (6,7,8):
            h.rows.append(bit('Floor_Stone',px(0),py(j*s),0,look=32,paint=FLOOR))
            h.zones.append(h.group)
        for i in range(-5,1):
            h.rail(i,s*8.5,0,s*90,8)
        for j in (3,4,5,6,7):
            h.rail(-6.5,s*j,0,180,8)
        for j in (2,8):
            h.rail(-5.5,s*j,0,180,8)
        for j in (2.5,7.5):
            h.rail(-6,s*j,0,-90*s if j<4 else 90*s,8)
        for i in (-5,-4,-2,-1):
            for j in (3,7):
                plant(18 if i in (-5,-1) else 14,i,s*j,s*90)
                plant(39,i,s*(j+(.84 if j<5 else -.84)),i*30)
                plant(38,i+.21,s*(j+(.47 if j<5 else -.47)),i*37)
        for i in (-4.9,-1):
            plant(80,i,s*2.14,-90*s)
            plant(80,i,s*7.9,90*s)
        for j in (3,7):
            plant(75,-6,j*s,s*90)
        for j in (4,6):
            plant(16,-6,j*s)
        plant(36,-3,5*s,90*s)
        plant(39,-3.57,5*s)
        plant(39,-2.43,5*s)
        plant(75,-3,2.53*s,s*90)
        plant(46,-5.2,5*s)
    return h


def layout():
    h=body()
    furnish(h)
    return h,gardens()

def designs():
    groups=layout()
    result=[]
    for k,g in enumerate(groups):
        a=tmpl('%02d %s · %s'%(k+1,PARTS[k],HOUSE_NAME),g.rows)
        a['snapOverrides']=[0]
        assert a['entries'][0]['loc']==dict(x=150 if not k else -150,y=0,z=0)
        result.append(a)
    return result
