using CUE4Parse;
using CUE4Parse.Compression;
using CUE4Parse.FileProvider.Vfs;
using CUE4Parse.UE4.Assets;
using CUE4Parse.UE4.Versions;
using System.Text.RegularExpressions;
using Newtonsoft.Json;

// Read only the two local, unencrypted packages used in the offline study.
var game=Environment.GetEnvironmentVariable("ASA_STUDIO_GAME")??@"C:\Program Files (x86)\Steam\steamapps\common\ARK Survival Ascended\ShooterGame";
var oodle=@"C:\ADK101\Engine\Binaries\DotNET\UnrealBuildTool\runtimes\win-x64\native\oo2core.dll";
OodleHelper.Initialize(new OodleDotNet.Oodle(oodle));
var mods=Path.Combine(game,@"Binaries\Win64\ShooterGame\Mods\83374");
var archives=new List<string>(){Path.Combine(game,@"Content\Paks\global.utoc")};
foreach(var id in new[]{"1062233","1179719"}){
    foreach(var dir in Directory.GetDirectories(mods,id+"_*")){
        foreach(var file in Directory.GetFiles(dir,"*.utoc",SearchOption.AllDirectories)){
            using var fp=File.OpenRead(file);fp.Position=80;
            var flags=fp.ReadByte();if(flags<0||(flags&2)!=0)continue;
            archives.Add(file);
        }
    }
}
using var p=new Reader(archives,new VersionContainer(Enum.Parse<EGame>(Environment.GetEnvironmentVariable("STUDIO_UE")??"GAME_UE5_8"))) { ReadScriptData=false, ReadShaderMaps=false, ReadNaniteData=false, SkipReferencedTextures=true,UseLazyPackageSerialization=true };
p.Initialize();var n=p.Mount();p.PostMount();
Console.WriteLine("Local mod readers: "+n+" files "+p.Files.Count);
if(p.MountedVfs.Any(a=>a.IsEncrypted))throw new Exception("Encrypted archive excluded");
var dest=Path.GetFullPath(Path.Combine(Environment.CurrentDirectory,"../../output/skins/cooked"));
Directory.CreateDirectory(dest);
var ids=new Dictionary<string,string>{
 {"CastleCraftStructures","/BaseCastleSkins/StructureSkin_Tileset_Decor"},
 {"ArkitectsParadise","/Structures/Buildings/ClearGlass/StructureSkin_ClearGlass"}
};
int found=0;
foreach(var (plugin,suffix) in ids){
 var prefix="ShooterGame/Mods/"+plugin+"/Content";
 var key=prefix+suffix+".uasset";
 if(!p.Files.TryGetValue(key,out var f)||f.Size>4000000)continue;
 var part=Path.GetFileNameWithoutExtension(key);
 IPackage pack=p.LoadPackage(f);
 var cdo=pack.GetExportIndex("Default__"+part+"_C",StringComparison.Ordinal);
 var obj=cdo<0?null:pack.GetExport(cdo);
 if(obj==null||obj.Properties.All(t=>t.Name.Text!="SkinData"))continue;
 var doc=JsonConvert.SerializeObject(obj,Formatting.Indented);
 File.WriteAllText(Path.Combine(dest,part+".json"),doc);
 var names=Regex.Matches(doc,@"""/"+plugin+@"/([A-Za-z0-9_/-]*/(SM_[A-Za-z0-9_]+))\.")
    .Select(m=>(rel:m.Groups[1].Value,baseName:m.Groups[2].Value)).Distinct().ToArray();
 if(plugin=="ArkitectsParadise"&&p.Files.TryGetValue(prefix+"/Structures/Buildings/ClearGlass/Materials/MIC_ClearGlass.uasset",out var mat)){
  IPackage material=p.LoadPackage(mat);
  var mi=material.GetExportIndex("MIC_ClearGlass",StringComparison.Ordinal);
  if(mi>=0)File.WriteAllText(Path.Combine(dest,"MIC_ClearGlass.json"),JsonConvert.SerializeObject(material.GetExport(mi),Formatting.Indented));
 }
 int read=0;
 foreach(var (rel,baseName) in names){
  if(!p.Files.TryGetValue(prefix+"/"+rel+".uasset",out var mesh)||mesh.Size>10000000)continue;
  File.WriteAllBytes(Path.Combine(dest,baseName+".mesh"),mesh.Read());
  read++;
 }
 Console.WriteLine(part+" model packages "+read+"/"+names.Length);
 found++;
}
return found==2?0:1;
sealed class Reader(List<string> paths,VersionContainer version):AbstractVfsFileProvider(version,StringComparer.OrdinalIgnoreCase){
 public override void Initialize(){foreach(var path in paths)RegisterVfs(path);}
}

