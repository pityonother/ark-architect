// Bake the existing editor's actual component thumbnails once, outside the user profile.
const fs=require('node:fs'),p=require('node:path'),crypto=require('node:crypto')
const {chromium}=require('playwright-core'),es=require('esbuild')
const out=p.resolve(process.argv[2])
process.chdir(p.resolve(__dirname,'..'))
async function run(){
 fs.mkdirSync(out,{recursive:true})
 const {data,skins}=require('../bundle_data.cjs')()
 const {materials,meshes}=data,paths=Object.entries(data.catalog.classes).filter(([,c])=>c.item).map(([k])=>k)
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--enable-webgl','--use-angle=d3d11','--enable-unsafe-swiftshader']})
 try{
  const page=await browser.newPage({viewport:{width:500,height:500}})
  await page.context().setOffline(true)
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  await page.setContent('<div><canvas width="420" height="380"></canvas></div>')
  const code=es.buildSync({absWorkingDir:process.cwd(),entryPoints:['src/view.js'],bundle:true,minify:true,write:false,format:'iife',globalName:'ArkRender'}).outputFiles[0].text
  await page.addScriptTag({content:code})
  await page.evaluate(()=>{window.bin=[];window.mats={}})
  const bytes=skins.bin
  for(let pos=0;pos<bytes.length;pos+=3*1048576)await page.evaluate(b=>bin.push(b),bytes.subarray(pos,pos+3*1048576).toString('base64'))
  const {maps,...other}=materials,keys=Object.keys(maps)
  for(let pos=0;pos<keys.length;pos+=60)await page.evaluate(m=>{Object.assign(mats,m)},Object.fromEntries(keys.slice(pos,pos+60).map(k=>[k,maps[k]])))
  await page.evaluate(data=>{
   data.materials.maps=mats
   window.view=new ArkRender.View(document.querySelector('canvas'),data,Uint8Array.fromBase64(bin.join('')).buffer)
   bin.length=0
  },{materials:other,meshes,catalog:{classes:data.catalog.classes}})
  const index={}
  for(let n=0;n<paths.length;n+=16){
   const selected=paths.slice(n,n+16)
   const images=await page.evaluate(async paths=>{
    for(const path of paths)view.thumb(path)
    await Promise.all([...view.surfaces.tex.values()].map(t=>t.userData.ready))
    if(view.surfaces.failures)throw Error('Texture errors: '+view.surfaces.failures)
    return await Promise.all(paths.map(async path=>{
     const img=new Image();img.src=view.thumb(path);await img.decode()
     const c=document.createElement('canvas');c.width=img.width;c.height=img.height
     const cx=c.getContext('2d');cx.drawImage(img,0,0)
     if(!cx.getImageData(0,0,c.width,c.height).data.some((x,i)=>i%4===3&&x))throw Error('Empty thumbnail '+path)
     return c.toDataURL('image/webp',.92).split(',')[1]
    }))
   },selected)
   images.forEach((s,i)=>{
    const b=Buffer.from(s,'base64'),id=crypto.createHash('sha256').update(b).digest('hex').slice(0,24)
    index[selected[i]]=id
    const name=p.join(out,id+'.webp')
    if(!fs.existsSync(name))fs.writeFileSync(name,b,{flag:'wx'})
   })
   if(n%128===0)console.log('Rendered',n+selected.length,'/',paths.length)
  }
  if(errors.length)throw Error(errors.slice(0,5).join(', '))
  fs.writeFileSync(p.join(out,'index.json.tmp'),JSON.stringify(index))
  fs.renameSync(p.join(out,'index.json.tmp'),p.join(out,'index.json'))
  console.log('Checked',Object.keys(index).length,'component thumbnails')
 }finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
