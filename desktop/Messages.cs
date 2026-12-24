using System.IO;
using System.Text.Json;
using System.Diagnostics;
using Microsoft.Web.WebView2.Core;

namespace ArkArchitect;

internal sealed partial class MainWindow
{
    private int busy;
    private bool closing;
    private long generation;

    private async void Message(object? sender, CoreWebView2WebMessageReceivedEventArgs e)
    {
        if(stopped||!Trusted(e.Source)||!Trusted(Core.Source))return;
        var originPage=generation;
        int id=0;
        busy++;
        try
        {
            await serial.WaitAsync();
            var message=e.WebMessageAsJson;
            if(message.Length>128*1024*1024)throw new InvalidDataException("消息超过本机大小限制。");
            using var doc=JsonDocument.Parse(message);
            var arg=doc.RootElement;
            id=arg.GetProperty("id").GetInt32();
            var action=arg.GetProperty("action").GetString();
            string scope=arg.TryGetProperty("scope",out var k)?k.GetString()??"":"home";
            object? result;
            switch(action)
            {
                case "boot":
                    var draft=await Task.Run(()=>workspace.Read(scope,0));
                    string? requested=null;
                    if(initial is string f && new FileInfo(f).Length<=64*1024*1024){
                        requested=await File.ReadAllTextAsync(f); initial=null;
                    }
                    result=new{draft,requested,summary=catalog.Summary,revision=catalog.Revision,testing=options.TestFolder!=null};
                    break;
                case "save":
                    var body=arg.GetProperty("body").GetString()!;
                    var kind=arg.GetProperty("kind").GetString()!;
                    result=await Task.Run(()=>workspace.Save(scope,body,kind));
                    break;
                case "history":
                    int start=arg.GetProperty("offset").GetInt32();
                    result=await Task.Run(()=>workspace.Recent(scope,start));
                    break;
                case "read":
                    var key=arg.GetProperty("version").GetInt64();
                    result=await Task.Run(()=>workspace.Read(scope,key));
                    break;
                case "stats":
                    result=catalog.Stats();break;
                case "collection":
                case "sitePhotos":
                case "rosePackage":
                case "demoProject":
                case "hammerStart":
                case "hammerPoll":
                case "hammerCancel":
                case "hammerFolder":
                case "hammerReport":
                    result=await Task.Run(()=>Construction(action,arg));break;
                case "folder":
                    var dir=arg.GetProperty("target").GetString() switch {
                        "library"=>catalog.Folder,
                        "workspace"=>workspace.Folder,
                        _=>throw new InvalidDataException()
                    };
                    if(options.TestFolder==null)Process.Start(new ProcessStartInfo(dir){UseShellExecute=true});
                    result=true;break;
                case "ready":
                    var elapsed=options.Clock.Elapsed.TotalMilliseconds;
                    result=new{elapsed};
                    if(options.TestFolder!=null){
                        var report=new{elapsed,stats=catalog.Stats(),msedge=Core.Environment.BrowserVersionString};
                        File.WriteAllText(Path.Combine(options.TestFolder,"ready.json"),JsonSerializer.Serialize(report));
                    }
                    break;
                case "navigate":
                    var suffix=arg.GetProperty("target").GetString() switch{
                        "home"=>"","garden"=>"?showroom=1","gallery"=>"?library=1#wikily","collection"=>"?collection=1",
                        _=>throw new InvalidDataException()
                    };
                    generation++;
                    Core.Navigate(EntryPoint+suffix);return;
                case "exitTest" when options.TestFolder!=null:
                    closing=true;return;
                default:throw new InvalidDataException("不支持的操作。");
            }
            if(!stopped&&originPage==generation&&Trusted(Core.Source))
                Core.PostWebMessageAsJson(JsonSerializer.Serialize(new{id,result}));
        }
        catch(Exception ex)
        {
            if(!stopped&&originPage==generation&&Trusted(Core.Source))
                Core.PostWebMessageAsJson(JsonSerializer.Serialize(new{id,error=ex.Message}));
        }
        finally
        {
            serial.Release();
            if(--busy==0&&closing&&!stopped)_=Dispatcher.BeginInvoke(new Action(Close));
        }
    }
}
