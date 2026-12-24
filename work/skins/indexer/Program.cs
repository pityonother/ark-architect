using CUE4Parse;
using CUE4Parse.Compression;
using CUE4Parse.FileProvider.Vfs;
using CUE4Parse.UE4.Assets;
using CUE4Parse.UE4.Versions;
using System.Text.RegularExpressions;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

// Local, read-only cosmetic discovery. No game code or Blueprints are executed.
// Start from work/. Per-mod registration is the authority for skin IDs.
var game=Environment.GetEnvironmentVariable("ASA_STUDIO_GAME")??@"C:\Program Files (x86)\Steam\steamapps\common\ARK Survival Ascended\ShooterGame";
var adk=Environment.GetEnvironmentVariable("ASA_DEVKIT")??@"C:\ADK101";
var oodle=Path.Combine(adk,@"Engine\Binaries\DotNET\UnrealBuildTool\runtimes\win-x64\native\oo2core.dll");
var root=Path.GetFullPath(Environment.GetEnvironmentVariable("ASA_STUDIO_CACHE")??"output/skins/index");
Directory.CreateDirectory(root);
var mods=Path.Combine(game,@"Binaries\Win64\ShooterGame\Mods\83374");
OodleHelper.Initialize(new OodleDotNet.Oodle(oodle));
var archives=new List<string>{Path.Combine(game,@"Content\Paks\global.utoc")};
var inventory=new Dictionary<string,Install>(StringComparer.OrdinalIgnoreCase);
var skipped=new List<string>();
// A separate private cache keeps preview-only downloads out of the game.
// When the same ID exists in the game, always use that installation.
var extras=Path.GetFullPath(Environment.GetEnvironmentVariable("ASA_STUDIO_MODS")??"../local-data/curseforge/83374");
var installed=Directory.GetDirectories(mods);
var installedIds=installed.Select(d=>Path.GetFileName(d).Split('_')[0]).ToHashSet();
var local=Directory.Exists(extras)?Directory.GetDirectories(extras).Where(d=>!installedIds.Contains(Path.GetFileName(d).Split('_')[0])):[];
foreach(var dir in installed.Concat(local).OrderBy(x=>x)){
    var m=Regex.Match(Path.GetFileName(dir),@"^(\d+)_(\d+)$");
    if(!m.Success)continue;
    int id=int.Parse(m.Groups[1].Value);string version=m.Groups[2].Value;
    foreach(var plugin in Directory.GetDirectories(dir)){
        string name=Path.GetFileName(plugin);
        var descriptor=Path.Combine(plugin,name+".uplugin");
        if(!File.Exists(descriptor))continue;
        string title=name;
        try{title=(string?)JObject.Parse(File.ReadAllText(descriptor))["FriendlyName"]??name;}catch(JsonException){}
        var paths=new List<string>();
        foreach(var file in Directory.GetFiles(plugin,"*.utoc",SearchOption.AllDirectories)){
            using var fp=File.OpenRead(file);
            fp.Position=80;
            var flags=fp.ReadByte();if(flags<0||(flags&2)!=0){skipped.Add(name+":protected");continue;}
            paths.Add(file);
        }
        var record=new Install(id,version,title,paths.ToArray());
        if(!inventory.TryGetValue(name,out var cur)||long.Parse(version)>long.Parse(cur.Version))inventory[name]=record;
    }
}
foreach(var x in inventory.Values)archives.AddRange(x.Files);
var versionId=Enum.Parse<EGame>(Environment.GetEnvironmentVariable("STUDIO_UE")??"GAME_UE5_8");
using var p=new Reader(archives,new VersionContainer(versionId)){ReadScriptData=false,ReadShaderMaps=false,ReadNaniteData=false,SkipReferencedTextures=true,UseLazyPackageSerialization=true};
p.Initialize();var mounted=p.Mount();p.PostMount();
if(p.MountedVfs.Any(x=>x.IsEncrypted))throw new Exception("Encrypted archive excluded");
Console.WriteLine("Local installs "+inventory.Count+", mounted "+mounted+", files "+p.Files.Count);
var rootAssets=p.Files.Keys.Where(x=>x.StartsWith("ShooterGame/Mods/") && x.EndsWith(".uasset",StringComparison.OrdinalIgnoreCase)&&x.Contains("/Content/")).ToArray();
var group=rootAssets.GroupBy(k=>k.Split('/')[2]).ToDictionary(g=>g.Key,g=>g.Order().ToArray(),StringComparer.OrdinalIgnoreCase);
string? Resolve(string? path){
    if(string.IsNullOrWhiteSpace(path)||path[0]!='/'||path.IndexOf('/',1)<0)return null;
    var ar=path.Split('.',2)[0].Substring(1).Split('/',2);
    return "ShooterGame/Mods/"+ar[0]+"/Content/"+ar[1]+".uasset";
}
CUE4Parse.UE4.Assets.Exports.UObject? Load(string? key,bool cdo=false,int limit=16000000){
    if(key==null||!p.Files.TryGetValue(key,out var f)||f.Size>limit)return null;
    var pkg=p.LoadPackage(f);string name=Path.GetFileNameWithoutExtension(key);
    int idx=pkg.GetExportIndex(cdo?"Default__"+name+"_C":name,StringComparison.Ordinal);
    return idx<0?null:pkg.GetExport(idx);
}
void Save(string filename,object o){
    var dest=Path.Combine(root,filename);
    Directory.CreateDirectory(Path.GetDirectoryName(dest)!);
    // Concurrent collectors may be refreshing the same versioned material.
    var temp=dest+"."+Guid.NewGuid().ToString("N")+".part";
    try{
        File.WriteAllText(temp,JsonConvert.SerializeObject(o,Formatting.None));
        File.Move(temp,dest,true);
    }finally{File.Delete(temp);}
}
void Discover(){
    var records=new JArray();
    var stats=new JArray();
    var seen=new HashSet<string>();
    foreach(var (name,info) in inventory.OrderBy(x=>x.Value.Id)){
        var assets=group.GetValueOrDefault(name)??Array.Empty<string>();
        var candidates=assets.Where(x=>Regex.IsMatch(Path.GetFileNameWithoutExtension(x),@"(?i)mod[_ ]?data|[_ ]?data[_ ]?asset|^MDA[_ ]|^mod_|^DA_")||(x.Split('/').Length==5&& !Regex.IsMatch(Path.GetFileName(x),@"(?i)icon|texture|^T_|^Primal|^SM_|^MI_|^WBP"))).Distinct().ToArray();
        int num=0,read=0;
        foreach(string key in candidates){
            try{
                var obj=Load(key,false,1500000);
                if(obj==null||!obj.Properties.Any(t=>t.Name.Text=="ModCustomCosmeticEntries"))continue;
                var recordsIn=JObject.FromObject(obj)["Properties"]?["ModCustomCosmeticEntries"];
                if(recordsIn==null)continue;
                foreach(var t in recordsIn){
                    var skin=(string?)t["ModSkinStructure"]?["AssetPathName"];
                    if(skin==null||skin=="None"||skin.Length==0)continue;
                    int? id=(int?)t["CosmeticID"];if(id==null||id<0||!seen.Add(info.Id+"|"+id+"|"+skin))continue;
                    var row=new JObject{["id"]=info.Id,["version"]=info.Version,["plugin"]=name,["cid"]=id,["skin"]=skin,
                      ["title"]=t["CustomCosmeticSkinDescriptiveName"],["item"]=t["ModSkinItem"]?["AssetPathName"],
                      ["targets"]=new JArray(t["ApplyToClasses"]?.Select(y=>(string?)y["AssetPathName"])??Enumerable.Empty<string>() )};
                    num++;
                    try{
                        var bp=Load(Resolve(skin),true);
                        if(bp!=null){
                           var json=JObject.FromObject(bp);
                           row["base"]=json["Template"]?["ObjectPath"];
                           row["props"]=json["Properties"]; read++;
                           // SingleSwap keeps VRT 0 on the default component.
                           // Follow only an export from this same skin package.
                           if(name=="Trees" && row["props"]?["SkinVariants"] is JArray &&
                              (string?)row["props"]?["MyStaticMesh"]?["ObjectPath"] is string reference){
                               var parts=reference.Split('.',2);
                               if(parts.Length==2 && parts[0]==skin.Split('.')[0] &&
                                  int.TryParse(parts[1],out var index) && index>=0 &&
                                  p.Files.TryGetValue(Resolve(skin)!,out var file)){
                                   var pkg=p.LoadPackage(file);
                                   if(index<pkg.ExportMapLength && pkg.GetExport(index) is {} component){
                                       var mesh=JObject.FromObject(component);
                                       if((string?)mesh["Type"]=="StaticMeshComponent" &&
                                          (string?)mesh["Outer"]?["ObjectPath"]==parts[0]+"."+pkg.GetExportIndex("Default__"+Path.GetFileNameWithoutExtension(file.Path)+"_C",StringComparison.Ordinal))
                                           row["defaultComponent"]=mesh["Properties"];
                                   }
                               }
                           }
                        }
                    }catch(Exception ex){row["readError"]=ex.GetType().Name;}
                    records.Add(row);
                }
            }catch(Exception e){skipped.Add(name+":"+Path.GetFileName(key)+":"+e.GetType().Name);}
        }
        stats.Add(new JObject{["id"]=info.Id,["plugin"]=name,["version"]=info.Version,["title"]=info.Title,["archives"]=info.Files.Length,["registered"]=num,["properties"]=read});
        if(num>0)Console.WriteLine($"{name} {read}/{num}");
    }
    Save("inventory.json",new {installed=stats,skipped,reader=versionId.ToString()});
    Save("registrations.json",records);
    Console.WriteLine("Structure skins registered "+records.Count);
}
if(args.Length==0||args[0]=="scan")Discover();
// Extract only the local rendering inputs referenced by the selected registered entries.
string CachePath(string kind,string package){
    var pack=package.Split('.')[0];
    var plugin=pack.Split('/')[1];
    var version=inventory.GetValueOrDefault(plugin)?.Version??"0";
    var token=System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(pack+"@"+version));
    return kind+"/"+Convert.ToHexString(token).ToLowerInvariant()[..26];
}
void Collect(string setName){
    if(!Regex.IsMatch(setName,@"^[A-Za-z0-9_-]+$"))throw new ArgumentException(nameof(setName));
    var jobs=JObject.Parse(File.ReadAllText(Path.Combine(root,setName+".request.json")));
    var misses=new Dictionary<string,string>();
    int count=0,loads=0;
    foreach(var kind in new[]{"mesh","material","texture"}){
        var list=jobs[kind];if(list==null)continue;
        foreach(string spec in list.Values<string>().OfType<string>()){
            var key=Resolve(spec);
            if(key==null||!p.Files.TryGetValue(key,out var data)){misses[spec]="not-in-installed-pack";continue;}
            var rel=CachePath(kind,spec);
            var meta=Path.Combine(root,rel+".json");
            // This revision's one fallback LOD contains only the trunk. Its
            // second material is present exclusively on the streamed pages.
            if(kind=="mesh" && spec=="/Trees/vegetation/arbrefleuri/rose/rose" &&
               inventory["Trees"].Version=="9404131"){
                var stem=Path.Combine(root,rel);
                if(!File.Exists(stem+".verts") || !File.Exists(stem+".tris")){
                    Directory.CreateDirectory(Path.GetDirectoryName(stem)!);
                    if(data.Size>2*1024*1024 || !p.Files.TryGetValue(Path.ChangeExtension(key,".ubulk"),out var bulk) ||
                       bulk.Size>64*1024*1024)throw new InvalidDataException("Missing flower pages in "+spec);
                    FlowerMesh.Collect(p.LoadPackage(data),new VersionContainer(versionId),data.Read(),bulk.Read(),stem);
                }
            }
            if(File.Exists(meta)&& (kind=="material"?MaterialParameters.Current(meta,spec):File.Exists(Path.Combine(root,rel+".dat")))){count++;continue;}
            if(data.Size>128*1024*1024){misses[spec]="large";continue;}
            try{
                var obj=Load(key,false,128*1024*1024);
                if(obj==null){misses[spec]="not-readable";continue;}
                var record=JObject.FromObject(obj);
                var details=record["Properties"] as JObject??new JObject();
                Directory.CreateDirectory(Path.Combine(root,kind));
                string target=Path.Combine(root,rel+".dat");
                bool Write(byte[] payload){
                    if(payload.Length<4)return false;
                    File.WriteAllBytes(target+".part",payload);
                    File.Move(target+".part",target,true);return true;
                }
                if(kind=="mesh"){
                    if(record["Type"]?.ToString()!="StaticMesh"||!Write(data.Read())){misses[spec]="not-static";continue;}
                    Save(rel+".json",new{path=spec,materials=details["StaticMaterials"],bounds=details["ExtendedBounds"]});
                }else if(kind=="material"){
                    Save(rel+".json",new{path=spec,type=record["Type"],parent=(details["Parent"] as JObject)?["ObjectPath"],
                         color=details["VectorParameterValues"],scalars=details["ScalarParameterValues"],textures=details["TextureParameterValues"],
                         referenced=record.SelectTokens("$..ReferencedTextures").FirstOrDefault(),
                         fallback=record.SelectTokens("$..ReferencedDefaultTextures").FirstOrDefault(),
                         blend=details["BlendMode"],overrides=details["BasePropertyOverrides"],
                         parameterSchema=MaterialParameters.Schema,defaults=MaterialParameters.Defaults(record),
                         switches=MaterialParameters.Switches(details)});
                }else if(obj is CUE4Parse.UE4.Assets.Exports.Texture.UTexture2D tex){
                    if(record["VTData"] is JObject vt &&vt["ChunkIndexPerMip"] is JArray index && index.Count>0){
                        string bk=Path.ChangeExtension(key,".ubulk");
                        if(!p.Files.TryGetValue(bk,out var bulk)||bulk.Size>134217728){misses[spec]="texture-bulk";continue;}
                        int level=0;
                        int max=Math.Max((int)vt["Width"]!,(int)vt["Height"]!);
                        while(level+1<index.Count&&(max>>level)>512)level++;
                        int off=(int)vt["BaseOffsetPerMip"]![level]!;
                        int layer=(int)vt["TileDataOffsetPerLayer"]![0]!;
                        var info=vt["Chunks"]![(int)index[level]!]!;
                        if(info["CodecType"]?[0]?.ToString()!="RawGPU"||(int)vt["NumLayers"]! !=1){misses[spec]="texture-codec";continue;}
                        var tile=vt["TileOffsetData"]![level]!;
                        int start=checked(Convert.ToInt32(info["BulkData"]!["OffsetInFile"]!.ToString(),16)+off);
                        int size=checked((int)tile["Width"]!*(int)tile["Height"]!*layer);
                        var bytes=bulk.Read();
                        if(start<0||size<=0||size>bytes.Length-start||!Write(bytes.AsSpan(start,size).ToArray())){misses[spec]="texture-range";continue;}
                        Save(rel+".json",new{path=spec,format=tex.Format.ToString(),vt=true,srgb=tex.SRGB,
                              width=Math.Max(1,(int)vt["Width"]!>>level),height=Math.Max(1,(int)vt["Height"]!>>level),
                              tile=vt["TileSize"],border=vt["TileBorderSize"],layer,offsets=tile});
                    }else{
                        var mip=tex.PlatformData.Mips.Where(m=>m.SizeX>0&&m.SizeY>0&&Math.Max(m.SizeX,m.SizeY)<=2048)
                          .OrderBy(m=>Math.Abs(Math.Log2(Math.Max(m.SizeX,m.SizeY))-9)).FirstOrDefault(m=>m.BulkData?.Data is byte[] bytes && bytes.Length>=4);
                        if(mip?.BulkData?.Data is not byte[] bb||!Write(bb)){misses[spec]="texture-mip";continue;}
                        Save(rel+".json",new{path=spec,format=tex.Format.ToString(),vt=false,srgb=tex.SRGB,width=mip.SizeX,height=mip.SizeY});
                    }
                }else{misses[spec]="not-2d";continue;}
                count++;loads++;
                if(loads%250==0)Console.WriteLine($"{kind} {count} successful, {misses.Count} unavailable");
            }catch(Exception err){misses[spec]=err.GetType().Name+":"+err.Message[..Math.Min(110,err.Message.Length)];}
        }
    }
    Save(setName+".missing.json",misses);
    Console.WriteLine($"{setName}: {count} ready, {loads} updated, {misses.Count} unavailable");
}
if(args.Length==2&&args[0]=="collect")Collect(args[1]);
record Install(int Id,string Version,string Title,string[] Files);
sealed class Reader(List<string> paths,VersionContainer version):AbstractVfsFileProvider(version,StringComparer.OrdinalIgnoreCase){
 public override void Initialize(){foreach(var path in paths)RegisterVfs(path);}
}
