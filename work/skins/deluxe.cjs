// Resolve only uniform colorization masks seen in the local material instances.
// Hand-painted texture masks require per-pixel sampling and are left untouched.
const fs=require('node:fs'),path=require('node:path'),{createHash}=require('node:crypto')
const get=file=>JSON.parse(fs.readFileSync(file,'utf8'))
function channel(obj){
 const p=(obj.textures||[]).find(v=>v.ParameterInfo?.Name==='ColorizationMask')?.ParameterValue?.ObjectPath
 const name=(p||'').split('/').pop().match(/^T_(Red|Green|Blue|Cyan|Magenta|Yellow)(?:_VT)?\.\d+$/)
 return name?['Red','Green','Blue','Cyan','Magenta','Yellow'].indexOf(name[1]):-1
}
function pigments(folder){
 const file=path.join(folder,'all-catalog.json'),out={}
 if(!fs.existsSync(file))return out
 const sets=get(file).sets
 const pack=sets.find(x=>x.plugin==='DollhouseDeluxe')
 if(!pack)return out
 const cached=path.join(folder,'deluxe-dyes.json')
 const fallback=()=>{
  const local=fs.existsSync(cached)?get(cached):{}
  const dye=local[pack.plugin]
  return dye&&dye.version===pack.version&&dye.slots?local:{}
 }
 const {version}=pack,slots={},seen=new Set(),ambiguous=new Set()
 for(const k of fs.readdirSync(folder).filter(k=>/^all-material-\d+\.request\.json$/.test(k))){
  for(const p of get(path.join(folder,k)).material||[]){
   if(!p.startsWith('/DollhouseDeluxe/Materials/')||seen.has(p))continue
   seen.add(p)
   const key=createHash('sha256').update(p+'@'+version).digest('hex').slice(0,26)
   const where=path.join(folder,'material',key+'.json')
   if(!fs.existsSync(where))continue
   const d=get(where),name=p.split('/').pop()
   if(d.path!==p||!name)continue
   const i=channel(d)
   if(Object.hasOwn(slots,name)&&slots[name]!==i)ambiguous.add(name)
   slots[name]=i
  }
 }
 for(const [n,v] of Object.entries(slots))if(v<0||ambiguous.has(n))delete slots[n]
 if(!Object.keys(slots).length)return fallback()
 out[pack.plugin]={version,slots}
 return out
}
module.exports={pigments,channel}
