using System.Diagnostics;
using System.IO;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace ArkArchitect;

internal sealed partial class MainWindow
{
    private static readonly Regex JobId=new(@"\A\d{8}-\d{6}-[0-9a-f]{8}\z", RegexOptions.CultureInvariant);
    private string Runs=>Path.Combine(options.Workspace,"DevKit");
    private string Projects=>Path.Combine(options.Home,"Projects");
    private string Study=>Path.GetFullPath(Path.Combine(options.Home,"..","方舟工坊实测","绯蔷宫双锤研究"));

    // Accept a fixed report key, never a caller-supplied filename, protocol or command.
    private string ReportFile(string? report, string? jobId=null)
    {
        var parts=report switch {
            "manual"=>new[]{Study,"绯蔷宫施工手册.html"},
            "palace"=>new[]{Study,"逐件核查","构件实录.html"},
            "comparison"=>new[]{Study,"同机位对照","绯蔷宫实景对照.html"},
            "run" when !string.IsNullOrWhiteSpace(jobId)=>new[]{
                RunFolder(jobId)??throw new InvalidDataException("查不到该次实测。"),"构件实录.html"},
            _=>throw new InvalidDataException("没有对应的本机核对页。")
        };
        string path=parts[0];
        foreach(string name in parts.Skip(1)){
            if(!Directory.Exists(path)||File.GetAttributes(path).HasFlag(FileAttributes.ReparsePoint))
                return "";
            path=Path.Combine(path,name);
        }
        return File.Exists(path)&&!File.GetAttributes(path).HasFlag(FileAttributes.ReparsePoint)?path:"";
    }
    private string RosePhoto(string layer,int index)
    {
        if(index<1||index>9)throw new InvalidDataException("机位编号超出范围。");
        string key=layer switch{
            "mounted"=>"native","menu"=>"menu","rendered"=>"preview","sequence"=>"sequence",
            _=>throw new InvalidDataException("没有对应的实测阶段。")
        };
        if(index==2)return Path.Combine(Projects,"rose-"+layer+".png");
        return Path.GetFullPath(Path.Combine(options.Home,"..","方舟工坊实测","绯蔷宫皮肤复测","照片",
                                         FormattableString.Invariant($"{key}-{index:00}.png")));
    }

    private object? ReadPhoto(string layer,int camera)
    {
        string file=RosePhoto(layer,camera);
        if(!File.Exists(file))return null;
        using var stream=new FileStream(file,FileMode.Open,FileAccess.Read,FileShare.Read);
        if(stream.Length<24||stream.Length>12*1024*1024)
            throw new InvalidDataException("本机实测照片大小不符。");
        byte[] bytes=new byte[stream.Length];
        stream.ReadExactly(bytes);
        var list=Sample(Path.Combine(Projects,"index.json"));
        if(list is JsonElement obj && obj.GetProperty("rose").TryGetProperty("cameras",out var cameras)){
            string digest=Convert.ToHexStringLower(System.Security.Cryptography.SHA256.HashData(bytes));
            if(digest!=cameras[camera-1].GetProperty(layer).GetProperty("sha256").GetString())
                throw new InvalidDataException("照片与该机位的实测记录不符，已保留当前对照。");
        }else if(camera!=2)return null;
        return new {src="data:image/png;base64,"+Convert.ToBase64String(bytes)};
    }

    private static JsonElement? Sample(string path)
    {
        if(!File.Exists(path))return null;
        // The worker atomically publishes snapshots. Readers must not block rename.
        using var f=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.ReadWrite|FileShare.Delete);
        if(f.Length>32*1024*1024)throw new IOException("验证记录超过本机读取上限。");
        return JsonSerializer.Deserialize<JsonElement>(f);
    }
    private string? RunFolder(string? id)
    {
        if(string.IsNullOrEmpty(id)){
            if(!Directory.Exists(Runs))return null;
            id=Directory.EnumerateDirectories(Runs).Select(Path.GetFileName)
                .Where(d=>d!=null && JobId.IsMatch(d)).OrderDescending(StringComparer.Ordinal).FirstOrDefault();
            if(id==null)return null;
        }
        if(!JobId.IsMatch(id))throw new InvalidDataException("请指定有效的验证编号。");
        var path=Path.Combine(Runs,id);
        if(!Directory.Exists(path))return null;
        if(File.GetAttributes(path).HasFlag(FileAttributes.ReparsePoint))
            throw new InvalidDataException("验证目录不可重定向。");
        return path;
    }

    private static bool StillRunning(string path,JsonElement? status)
    {
        if(status?.GetProperty("done").GetBoolean()==true)return false;
        var launch=Sample(Path.Combine(path,"launch.json"));
        if(launch==null)return DateTime.UtcNow-Directory.GetCreationTimeUtc(path)<TimeSpan.FromSeconds(12);
        try {
            using var p=Process.GetProcessById(launch.Value.GetProperty("pid").GetInt32());
            return !p.HasExited && p.StartTime.ToUniversalTime().Ticks==launch.Value.GetProperty("started").GetInt64();
        } catch(ArgumentException){return false;}
          catch(InvalidOperationException){return false;}
    }
    private object StartRun(JsonElement arg)
    {
        var worker=Path.Combine(options.Home,"DevKit","worker.py");
        var python=Environment.GetEnvironmentVariable("ARK_ARCHITECT_PYTHON")??
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                         "Programs","Python","Python313","python.exe");
        if(!Path.IsPathFullyQualified(python)||!File.Exists(python)||!File.Exists(worker))
            throw new FileNotFoundException("找不到本机 Python 或 DevKit 验证模块。可设置 ARK_ARCHITECT_PYTHON 为 python.exe 的完整路径。");
        var active=RunFolder(null);
        if(active!=null && StillRunning(active,Sample(Path.Combine(active,"worker.json"))))
            throw new InvalidOperationException("本机工坊已有验证任务在运行。");
        var parts=arg.GetProperty("parts");
        var body=arg.GetProperty("body").GetString()!;
        var fingerprint=arg.GetProperty("fingerprint").GetString()!;
        if(parts.GetArrayLength() is <1 or >64 || body.Length>48*1024*1024 ||
           !Regex.IsMatch(fingerprint,@"\A[0-9a-f]{64}\z"))throw new InvalidDataException("实测工程或分段不完整。");
        var id=$"{DateTime.Now:yyyyMMdd-HHmmss}-{Guid.NewGuid().ToString("N")[..8]}";
        var folder=Path.Combine(Runs,id);
        Directory.CreateDirectory(folder);
        var job=new {id,parts,fingerprint,ledge=arg.GetProperty("ledge").GetBoolean(),
            snapTest=arg.GetProperty("snapTest").GetBoolean(),
            roseSequence=arg.TryGetProperty("roseSequence",out var staged)&&staged.GetBoolean(),
            roseCompact=arg.TryGetProperty("roseCompact",out var compact)&&compact.GetBoolean(),
            labSpeed=arg.TryGetProperty("quick",out var quick)&&quick.GetBoolean()?"quick":"stock",
            dreamhouse=arg.TryGetProperty("dreamhouse",out var cosmetics)&&cosmetics.GetBoolean()};
        File.WriteAllText(Path.Combine(folder,"project.arkwork"),body);
        File.WriteAllBytes(Path.Combine(folder,"job.json"),JsonSerializer.SerializeToUtf8Bytes(job));
        var start=new ProcessStartInfo(python){WorkingDirectory=Path.GetDirectoryName(worker)!,
            UseShellExecute=false,CreateNoWindow=true,WindowStyle=ProcessWindowStyle.Hidden};
        foreach(string token in new[]{"-I","-B","-X","utf8",worker,folder})start.ArgumentList.Add(token);
        using var p=Process.Start(start)??throw new InvalidOperationException("无法启动 DevKit 验证。");
        var launch=new {pid=p.Id,started=p.StartTime.ToUniversalTime().Ticks};
        File.WriteAllBytes(Path.Combine(folder,"launch.json"),JsonSerializer.SerializeToUtf8Bytes(launch));
        return new {id};
    }
    private object? Construction(string action,JsonElement arg)
    {
        if(action=="hammerReport"){
            string file=ReportFile(arg.GetProperty("key").GetString(),
                arg.TryGetProperty("job",out var task)?task.GetString():null);
            if(file.Length==0)throw new FileNotFoundException("缺少对应的核对页，请保留工坊旁的实测目录。");
            if(options.TestFolder==null)Process.Start(new ProcessStartInfo(file){UseShellExecute=true});
            return true;
        }
        if(action=="rosePackage"){
            var item=Sample(Path.Combine(Projects,"index.json"));
            if(item is not JsonElement obj || !obj.GetProperty("rose").TryGetProperty("sequence",out var sequence))
                throw new InvalidDataException("未安装分系列模板锤文件。");
            bool compact=arg.TryGetProperty("compact",out var five)&&five.GetBoolean();
            if(compact)sequence=Sample(Path.Combine(Projects,"rose-five.json"))
                ??throw new InvalidDataException("未安装五锤核对信息。");
            var file=Path.Combine(Projects,compact?"RoseFive.zip":"RoseFinish.zip");
            using var stream=new FileStream(file,FileMode.Open,FileAccess.Read,FileShare.Read);
            if(stream.Length is < 24 or > 4*1024*1024)
                throw new InvalidDataException("分系列包大小不符。");
            var bytes=new byte[stream.Length];
            stream.ReadExactly(bytes);
            string digest=Convert.ToHexStringLower(System.Security.Cryptography.SHA256.HashData(bytes));
            if(digest!=sequence.GetProperty("zipSha256").GetString())
                throw new InvalidDataException("模板文件与分系列实测记录不一致。");
            return Convert.ToBase64String(bytes);
        }
        if(action=="sitePhotos"){
            var key=arg.GetProperty("key").GetString();
            if(key is not ("clock" or "rose"))throw new InvalidDataException("没有对应的实测照片。");
            if(key=="rose" && arg.TryGetProperty("layer",out var layer)
               && layer.GetString() is "rendered" or "mounted" or "menu" or "sequence"){
                int camera=arg.TryGetProperty("camera",out var n)?n.GetInt32():2;
                return ReadPhoto(layer.GetString()!,camera);
            }
            string ImageUrl(string suffix)=>"data:image/jpeg;base64,"+
                Convert.ToBase64String(File.ReadAllBytes(Path.Combine(Projects,key+"-"+suffix+".jpg")));
            return new {site=ImageUrl("site"),preview=ImageUrl("preview")};
        }
        if(action=="collection"){
            var list=Sample(Path.Combine(Projects,"index.json"));
            var images=new Dictionary<string,string>();
            foreach(var item in new[]{"rose","clock"}){
                var cover=Path.Combine(Projects,item+".jpg");
                if(File.Exists(cover))images[item]="data:image/jpeg;base64,"+Convert.ToBase64String(File.ReadAllBytes(cover));
            }
            var angles=Enumerable.Range(1,9).Where(i=>File.Exists(RosePhoto("mounted",i))
                && File.Exists(RosePhoto("rendered",i)) && File.Exists(RosePhoto("menu",i))).ToArray();
            var sequenceAngles=angles.Where(i=>File.Exists(RosePhoto("sequence",i))).ToArray();
            var compact=File.Exists(Path.Combine(Projects,"RoseFive.zip"))?
                Sample(Path.Combine(Projects,"rose-five.json")):null;
            var reports=new[]{"manual","palace","comparison"}.Where(k=>ReportFile(k).Length>0).ToArray();
            return new {list,images,angles,sequenceAngles,compact,reports};
        }
        if(action=="demoProject"){
            var name=arg.GetProperty("key").GetString() switch{
                "rose"=>"rose","clock"=>"clock","original"=>"original",
                _=>throw new InvalidDataException("找不到该精选工程。")
            };
            return File.ReadAllText(Path.Combine(Projects,name+".arkwork"),Encoding.UTF8);
        }
        if(action=="hammerStart")return StartRun(arg);
        var requested=arg.TryGetProperty("job",out var q)?q.GetString():null;
        var path=RunFolder(requested);
        if(action=="hammerFolder"){
            string dir=arg.TryGetProperty("projects",out var c)&&c.GetBoolean()?Projects:
                path??throw new InvalidDataException("找不到该次实测的目录。");
            if(options.TestFolder==null)Process.Start(new ProcessStartInfo(dir){UseShellExecute=true});
            return true;
        }
        if(path==null)return null;
        var worker=Sample(Path.Combine(path,"worker.json"));
        bool running=StillRunning(path,worker);
        var cancel=Path.Combine(path,"cancel");
        if(action=="hammerCancel"){
            if(running && !string.IsNullOrEmpty(requested) && !File.Exists(cancel))
                using(File.Open(cancel,FileMode.CreateNew,FileAccess.Write,FileShare.Read)){}
            return running;
        }
        return new {id=Path.GetFileName(path),worker,running,cancelled=File.Exists(cancel),
                    hasReport=!running&&ReportFile("run",Path.GetFileName(path)).Length>0,
                    progress=Sample(Path.Combine(path,"progress.json")),summary=Sample(Path.Combine(path,"summary.json"))};
    }
}
