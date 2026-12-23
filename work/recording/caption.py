"""Optional captioned cut of the 32.20 second #212 workshop screen recording.
These timings match that recording only. The raw screen recording stays separate.
"""
from pathlib import Path
import re,os,subprocess,shutil
work=Path(__file__).resolve().parents[1]
out=work.parent/'outputs'
shots=work/'output/playwright/recorder'
shots.mkdir(exist_ok=True,parents=True)
ff=shutil.which('ffmpeg') or Path(os.getenv('LOCALAPPDATA'))/'Programs/OhMyGame/resources/app.asar.unpacked/node_modules/ffmpeg-static/ffmpeg.exe'
src=out/'ARK-212-Demo.mp4'
dst=out/'ARK-212-Demo-CN.mp4'
temp=shots/'captioned.mp4'
tracks=[
 (0,   '模板预览','蒸汽朋克小屋共 ~615 件~，先看石制外观'),
 (352, '金属换材','把 ~607 件~换成金属，拖动分界线对照原搭配'),
 (740, '施工复核','新增 ~18 对相交~，支撑关系没变'),
 (1000,'先放栏杆','先放 ~#336 栏杆~，可能挡住 #337 墙'),
 (1280,'交换顺序','改成~先放墙~，栏杆的检测盒就碰不到墙了'),
 (1600,'分段导出','也可以先建 ~614 件主体~，最后手动补栏杆'),
 (1940,'泰克换材','切换到~泰克版~，保留每件建筑的位置和朝向'),
 (2300,'放置检查','屋顶与~两段斜栏杆~相交，按默认规则预计不会拦截'),
 (2880,'夜景预览','两版都能预排 ~123 批~，实际建造还要看落点'),
]
duration=3220
def time(c,srt=False):
 h,x=divmod(c,360000);m,x=divmod(x,6000);s,x=divmod(x,100)
 return f'{h:02d}:{m:02d}:{s:02d},{x:02d}0' if srt else f'{h}:{m:02d}:{s:02d}.{x:02d}'
def run(args):
 p=subprocess.run([str(ff),'-hide_banner','-xerror','-y',*args],capture_output=True,cwd=shots)
 log=p.stderr.decode('utf-8','replace')
 if p.returncode:print(log[-2000:])
 p.check_returncode()
 return log
log=run(['-i',src,'-f','null','-'])
if '00:00:32.20' not in log or '1920x1080' not in log: raise ValueError('Check timings on the new source before rendering')
head="""[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
ScaledBorderAndShadow: yes
WrapStyle: 2
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Microsoft YaHei UI,51,&H00F5F7F8,&H00000000,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1
Style: Section,Microsoft YaHei UI,34,&H00D3E277,&H00000000,&H00000000,&H00000000,-1,0,0,0,100,100,1,0,1,0,0,5,0,0,0,1
Style: Id,Microsoft YaHei UI,25,&H00C6B096,&H00000000,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
events=[];srt=[]
def tag(style,x,y,caption,start=0,end=duration):
 events.append(f'Dialogue: 0,{time(start)},{time(end)},{style},,0,0,0,,{{\\pos({x},{y})}}{caption}')
tag('Section',210,1006,'方舟建筑工坊')
tag('Id',210,1048,'#212   /   LolsAtLance')
tag('Id',1712,1048,'DevKit 离线推演')
for i,(start,section,title) in enumerate(tracks):
 end=tracks[i+1][0] if i+1<len(tracks) else duration
 srt.append(f'{i+1}\n{time(start,True)} --> {time(end,True)}\n'+title.replace('~','')+'\n')
 tag('Section',1712,1006,section,start,end)
 tag('Sub',960,1026,re.sub('~([^~]+)~',lambda m:r'{\c&HD3E277&}'+m[1]+r'{\r}',title),start,end)
(shots/'explainer.ass').write_text(head+'\n'.join(events)+'\n',encoding='utf-8-sig')
vf=('scale=1728:972:flags=lanczos,pad=1920:1080:96:0:color=0x0b161f,setsar=1,'
 'drawbox=x=0:y=972:w=1920:h=2:c=0x26424b:t=fill,'
 'drawbox=x=347:y=995:w=2:h=62:c=0x2a4651:t=fill,drawbox=x=1571:y=995:w=2:h=62:c=0x2a4651:t=fill,'
 'ass=explainer.ass,format=yuv420p')
log=run(['-i',src,'-map','0:v:0','-an','-vf',vf,'-c:v','libx264','-crf','16','-preset','fast','-movflags','+faststart',temp])
for line in log.splitlines():
 if 'fontselect:' in line or 'Glyph ' in line:print(line)
assert 'not found' not in log and 'Glyph ' not in log
result=run(['-i',temp,'-f','null','-'])
assert '00:00:32.20' in result and re.search(r'frame=\s*966\b',result) and '1920x1080' in result
run(['-i',temp,'-vf',r"select='eq(n\,20)+eq(n\,140)+eq(n\,260)+eq(n\,330)+eq(n\,423)+eq(n\,528)+eq(n\,620)+eq(n\,785)+eq(n\,911)',crop=1920:108:0:972,tile=1x9",'-frames:v','1','-q:v','1','captions.jpg'])
run(['-ss','11.20','-i',temp,'-frames:v','1','-q:v','1','caption-frame.jpg'])
(out/'ARK-212-Demo.srt').write_text('\n'.join(srt),encoding='utf-8-sig')
temp.replace(dst)
print(dst.name,dst.stat().st_size,'966 decoded frames, 9 caption sections')
