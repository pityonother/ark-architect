import {partsFor} from '../work/atelier/styles.js'

export const themes={
 13:['绯瓦山庄','酒红瓦顶与塔楼门扇呼应，白色拱窗嵌入木构，花栏沿二层廊台展开。','在原有下沉区铺酒红与象牙白棋格砖，四周留蜜棕楼板，阁楼压暗。'],
 15:['黑曜金湾','以炭黑悬挑板框住整面玻璃，白石墙和暖金嵌条标出入口及水岸。','浅石外场过渡到胡桃木内厅，以奶白地毯围出会客区，天花板留暖白。'],
 16:['蔷薇海风','蓝绿釉瓦、白帆和绯色花栏，配浅杏色石墙和湖蓝木架。','风塔中央用六片三角楼板拼出蓝白风轮，暖色踏步接入木屋。']
}

const deluxe='1375642|48115', ornament='1375642|48117',stone='1376200|1',wood='1376200|3'
const marble='1062233|219',fine='1062233|212',plaster='1176885|1025'

function chalet(tag,z){
 if(tag==='ceiling_square'&&z===-75)return [deluxe,11,[115,2,107,,15],'下沉棋格砖']
 if(tag.startsWith('roof')||tag.startsWith('ramp')&&z>800)
  return [deluxe,11,[2,107,2,2],'酒红瓦顶']
 if(/^(stairs|ramp)/.test(tag))return [wood,0,[16,107,108,16,16,16],'蜜棕踏步']
 if(tag.startsWith('ceiling'))return [deluxe,38,[z>1100?108:16,107,,,15],'暖木楼板']
 if(tag.startsWith('pillar'))return [deluxe,8,[107,107,107,107,107,107],'原木梁柱']
 if(tag==='railing'&&z>700)return [deluxe,10,[,107,91],'二层花栏']
 if(tag.startsWith('railing'))return [deluxe,6,[,107,112],'铜木廊栏']
 if(tag==='gateframe'||tag==='gate')return [stone,0,[115,108,116,109,105,107],'大门']
 if(tag.startsWith('door_'))return [deluxe,2,[111,108,2,107,107],'酒红门扇']
 if(tag==='wall_doorway_double')return [wood,0,[107,115,107,115,109,107],'内门框']
 if(tag.startsWith('wall_doorway'))return [deluxe,1,[115,111,107,114,107],'门框']
 if(tag==='wall_large')return [ornament,9,[107,115,114,115,107],'大山墙']
 if(tag==='wall'&&z<0)return ['1062233|311',0,[],'石砌基脚']
 if(tag==='wall')return [450,1350].includes(z)?[ornament,54,[],'白色拱窗']:[ornament,17,[115,107,107,,108],'雪色格墙']
 if(tag==='wall_quarter')return [plaster,1,[107,115,115],'雪色裙墙']
 if(tag.startsWith('wall_sloped'))return [deluxe,38,[115,,107,,108],'斜山墙']
}

function bay(e,tag,z){
 const x=Math.round(e.loc.x), y=Math.round(e.loc.y)
 if(tag==='floor_square'&&e.skinVariant===310&&x>=-45&&x<=855&&y>=-1968&&y<=-768)
   return [deluxe,3,[115,,,,104],'内厅地毯']
 if(tag.startsWith('floor'))return e.skinVariant===310?[deluxe,8,[,,16,,115],'胡桃木内厅']:[stone,0,[104,100,100],'临水石台']
 if(tag.startsWith('ceiling'))return [deluxe,37,[,98,z>=2100?99:15,,115],'悬挑楼板']
 if(tag.startsWith('stairs'))return [wood,0,[16,107,108,16,16,16],'内梯']
 if(tag.startsWith('pillar'))return [deluxe,7,[99,98,98,98,98,98],'炭黑立柱']
 if(tag==='gate'||tag.startsWith('door'))return [fine,0,[],'木色入口']
 if(tag==='gateframe'||tag.startsWith('wall_doorway'))return [marble,0,[],'石材门框']
 if(tag.startsWith('wall')){
   if(e.skinVariant===212)return [fine,0,[],'暖木饰板']
   if(e.skinVariant===1025||tag==='wall_quarter'&&z===915&&Math.round(e.loc.x)===-795&&e.loc.y>1000)return [deluxe,40,[,,117],'水岸金线']
   if(tag==='wall_quarter'&&[1365,2115].includes(z))return [deluxe,40,[,,98],'黑色檐口']
   return [deluxe,tag==='wall_large'?20:40,[,,105],'白石墙']
 }
}

function mill(e,tag,z){
 if(tag.startsWith('floor'))return ['1375642|48119',6,[115,104,,,105],'庭院嵌石']
 if(tag.startsWith('roof')||tag==='ramp_quarter')return [deluxe,8,[123,115,123,123],'孔雀蓝屋瓦']
 if(tag.startsWith('pillar'))return [deluxe,5,[50,50,50,50,50,50],'海蓝木架']
 if(tag==='railing'||tag==='railing_half'){
   if(z>1700)return [null,0,[107,115,115],'塔冠']
   return [deluxe,10,[,106,91],'蔷薇花栏']
 }
 if(tag.startsWith('railing_sloped'))return [null,0,[49,49,49],'风翼边框']
 if(tag.startsWith('wall_sloped')&&e.skinVariant===1016)return [null,0,[106,106,106],'白帆风翼']
 if(tag.startsWith('ceiling')){
   if(z>1800)return [null,0,[49,106,115],'塔顶']
   if(z===240&&tag==='ceiling_triangle'&&Math.hypot(e.loc.x+300,e.loc.y-600)<230){
     const blue=(e.loc.x<-300)===(Math.round(e.loc.y)===600)
     return [null,0,[blue?123:55,,,,115],'六角拼花']
   }
   return [null,0,[e.colors?.[0]===117?15:115,50,,,115],'暖白楼面']
 }
 if(tag.startsWith('stairs'))return [deluxe,0,[,,,,15],'木台阶']
 if(tag.startsWith('wall')){
  if(z<140)return [ornament,39,[115],'浅色石基']
  return [plaster,tag==='wall_quarter'?1:0,[15,114,115],'奶杏墙面']
 }
}

// Each rule chooses a skin set and a true VRT. Filter colors against the actual
// host mesh after applying the look. Door, half-wall and roof variants differ.
export function design(e,i,t,lib,id){
 if(!Object.hasOwn(themes,id)||lib.protected(e)||e.skinData?.stringParams?.some(s=>s.startsWith('BSE^')))return null
 const a=lib.resolve(e)
 if(!a||a.partial||a.readOnly||lib.glass(a)!=null)return null
 const tag=lib.tag(e).toLowerCase(),z=Math.round(e.loc.z)
 const spec=id===13?chalet(tag,z):id===15?bay(e,tag,z):mill(e,tag,z)
 if(!spec)return null
 const [key,n,colors,zone]=spec
 const find=(s,v)=>lib.keys.get(lib.proxySets.get(s)+'|'+tag+'|'+v)
 const choices=key?[find(key,n),find(id===13?wood:plaster,0),find(fine,0)]:[a]
 for(const look of choices){
   if(!lib.can(look,e)||look.partial||lib.glass(look)!=null&&!(key===ornament&&n===54&&tag==='wall'))continue
   const next=lib.apply(e,look)
   if(lib.resolve(next)!==look)continue
   const dyes={}
   for(const {slot} of partsFor(next,lib))if(colors[slot])dyes[slot]=colors[slot]
   return {look:look===a?null:look,dyes,zone}
 }
 return null
}
