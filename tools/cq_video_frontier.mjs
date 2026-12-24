// Dye IDs are authored choices. Eligibility comes from the intersection of the
// template's host mask and the UV islands of the actual Frontier material.
import {partsFor} from '../work/atelier/styles.js'
import {paintMask} from '../work/paint/paint.js'

const sets={
 '小木屋':{
  roof:[107,108,99,107,109,98], wall:[16,109,108,16,107,110], beam:[108,107,109,108,99,107],
  floor:[16,109,111,108,109,16], frame:[109,108,107,109,111,99],
  reason:'木色样房的深屋面和暖色外墙。内层木板用较亮的黄褐色，区别于梁架'},
 'the treehouse':{
  roof:[49,108,99,49,107,100],wall:[16,109,108,110,107,108],beam:[107,109,108,107,99,107],
  floor:[111,16,109,108,16,109],frame:[108,109,49,108,110,99],
  reason:'树屋按林地主题搭配，深青屋面、树皮褐立柱和浅木楼梯贯穿各层环廊'},
 'boss fight platform':{
  floor:[99,100,98,108,107,100],wall:[100,99,110,100,99,109],beam:[99,107,110,99,108,107],
  reason:'竞技台采用暗色木铺面和少量皮革褐收边，衬托原蒸汽金属星纹与侧桥'},
 'Aberration':{
  roof:[100,107,99,109,108,98],wall:[108,109,107,16,99,110],beam:[107,108,109,108,99,110],
  floor:[109,110,108,111,108,16],frame:[109,107,110,108,111,100],
  reason:'双圆台以古铜和烟灰木串起上下层，保留蒸汽柱廊与海洋三角拼板'}
}
export function plan(e,i,t,lib){
 const style=sets[t.name],a=lib.resolve(e)
 if(!style||lib.sets[a?.s]?.plugin!=='DevKit/Frontier'||!paintMask(e))return
 const tag=lib.tag(e)
 const [kind,zone]=/^Roof/.test(tag)?['roof','屋面']:
  /^Ceiling_Quarter/.test(tag)?['beam','室内横梁']:
  /^(Ceiling|Floor)/.test(tag)?['floor','各层铺板']:
  /^(Ramp|Stairs|Ladder)/.test(tag)?['floor','楼梯与踏步']:
  /^(Railing|Pillar)/.test(tag)?['beam','廊柱和栏杆']:
  /Door|Gate|Window/.test(tag)?['frame','门窗边框']:['wall','内外墙板']
 const dyes={}
 for(const {slot} of partsFor(e,lib))dyes[slot]=style[kind][slot]
 return Object.keys(dyes).length?{zone,dyes,reason:style.reason}:null
}
