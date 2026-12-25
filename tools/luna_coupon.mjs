import {blank,addTo,baseline,emit} from './ray_luna_core.mjs'
const hub=blank('月环工艺试样'),add=addTo(hub)
const p=baseline(),ramp=p.right.template.entries.find(e=>e.structure.endsWith('Ramp_Tek_C')&&e.rot.yaw===0)
for(let y=-4;y<=4;y++)for(let x=-2;x<=2;x++)add({x,y,z:0,cid:48115,n:6,tag:'Floor_Square',zone:'floor'})
for(let y=-4;y<=4;y++){
  add({x:0,y,z:200,cid:1013,tag:'Pillar',zone:'post'})
  add({x:0,y,z:350,cid:48115,n:36,tag:'Ceiling_Square',zone:'deck'})
  add({x:-1,y,z:275,entry:ramp,zone:'slope'})
  const d=[-10,0,5,10,15,20,25,30,40][y+4]
  add({x:-1,y,z:275+d,n:35,cid:4120,pitch:90,scale:1.65,zone:'slope flat '+d})
  add({x:0,y,z:350+d,n:96,pitch:90,scale:.5,zone:'level '+d})
  add({x:1,y,z:50,n:6,scale:.34,pitch:[0,26,45,63.435,75,90,105,116.565,135][y+4],zone:'pitch '+y})
  for(let q=0;q<2;q++)add({x:2,y:y+q*(y+5)*.05,z:50,n:96,scale:.27,pitch:90,zone:'gap '+(y+5)*15+' '+q})
}
emit({hub},[],true)
