// Build browser-sized card assets for author uploads served at full resolution.
// Retain originals in cache/covers. No cropping or changes to the scene.
import {chromium} from 'playwright-core'
import fs from 'node:fs'
import {fileURLToPath} from 'node:url'
import {createHash} from 'node:crypto'
process.chdir(fileURLToPath(new URL('./cache/',import.meta.url)))
fs.mkdirSync('thumbs',{recursive:true})
const browser=await chromium.launch({channel:'chrome',headless:true})
try{
 const page=await browser.newPage()
 let count=0,total=0
 for(const name of fs.readdirSync('covers').filter(f=>f.endsWith('.img'))){
  const file='covers/'+name
  if(fs.statSync(file).size<97000)continue
  const image=fs.readFileSync(file)
  const out='thumbs/'+createHash('sha256').update(image).digest('hex')+'.webp'
  if(!fs.existsSync(out)){
   const result=await page.evaluate(async b64=>{
     const input=Uint8Array.fromBase64(b64)
     const im=await createImageBitmap(new Blob([input]))
     const scale=Math.min(1,640/im.width,550/im.height)
     const dest=document.createElement('canvas')
     dest.width=Math.max(1,Math.round(im.width*scale));dest.height=Math.max(1,Math.round(im.height*scale))
     const ctx=dest.getContext('2d')
     ctx.imageSmoothingQuality='high'
     ctx.drawImage(im,0,0,dest.width,dest.height)
     im.close()
     return dest.toDataURL('image/webp',.88).split(',')[1]
   },image.toString('base64'))
   fs.writeFileSync(out,Buffer.from(result,'base64'))
  }
  count++;total+=fs.statSync(out).size
 }
 console.log('Oversize originals with cached browser thumbnails',count,total)
}finally{await browser.close()}

