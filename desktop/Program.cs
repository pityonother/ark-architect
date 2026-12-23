using System.Diagnostics;
using System.IO;
using System.Text.Json;
using System.Windows;
using System.Windows.Media;
using System.Windows.Interop;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.Wpf;
using Microsoft.Win32;

namespace ArkArchitect;

internal static class Program
{
    [STAThread]
    public static int Main(string[] args)
    {
        var options = new Options(args);
        try
        {
            var app = new Application { ShutdownMode=ShutdownMode.OnMainWindowClose };
            using var window = new MainWindow(options);
            return app.Run(window);
        }
        catch(Exception ex){ options.Fail(ex); return 1; }
    }
}

internal sealed class Options
{
    internal readonly Stopwatch Clock = Stopwatch.StartNew();
    public string Home { get; } = AppContext.BaseDirectory;
    public string Workspace { get; }
    public string UserData { get; }
    public string? TestFolder { get; }
    public int TestPort { get; }
    public string Entry { get; }
    public string? InitialFile { get; }
    public Options(string[] args)
    {
        var test = Array.IndexOf(args,"--test-root");
        TestFolder=test>=0 && test+1<args.Length ? Path.GetFullPath(args[test+1]) : null;
        var port=Array.IndexOf(args,"--test-port");
        if(TestFolder!=null&&port>=0&&port+1<args.Length&&int.TryParse(args[port+1],out var n)&&n is >1024 and <65536)TestPort=n;
        Workspace=TestFolder??Path.GetFullPath(Path.Combine(Home,"..","..","local-data","desktop-workspace"));
        // A restored copy must not pick up another installation's browser drafts or favorites.
        var profile=Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(Workspace.ToUpperInvariant())))[..16];
        UserData=Path.Combine(TestFolder??Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"ArkArchitect","v2",profile),"WebView");
        Entry=args.Contains("--rose")?"?collection=1":args.Contains("--garden")?"?showroom=1":args.Contains("--gallery")?"?library=1#wikily":
            args.Contains("--skins")?"#skins":args.Contains("--empty") && TestFolder!=null?"?empty=1":"";
        InitialFile=args.FirstOrDefault(f=>f.EndsWith(".arkwork",StringComparison.OrdinalIgnoreCase)&&File.Exists(f));
    }
    public void Fail(Exception ex)
    {
        if(TestFolder!=null){
            Directory.CreateDirectory(TestFolder);
            File.WriteAllText(Path.Combine(TestFolder,"startup-error.txt"),ex.ToString());
        }else MessageBox.Show("方舟建筑工坊未能启动。\n\n"+ex.Message+"\n\n旧版、个人工程和安装数据均可保留。请检查 .NET 10 桌面运行时、WebView2 和资源索引。",
            "ARK Architect",MessageBoxButton.OK,MessageBoxImage.Error);
    }
}

internal sealed partial class MainWindow : Window, IDisposable
{
    private const string Origin="https://editor.ark-architect.test";
    private const string EntryPoint=Origin+"/index.html";
    private static readonly string BuildVersion=typeof(Program).Assembly.GetName().Version!.ToString(3);
    private readonly WebView2 surface = new();
    private readonly Options options;
    private readonly Catalog catalog;
    private readonly Workspace workspace;
    private readonly SemaphoreSlim serial = new(1,1);
    private CoreWebView2 Core=>surface.CoreWebView2;
    private bool stopped;
    private bool initialized;
    private string? initial;

    [DllImport("dwmapi.dll")]
    private static extern int DwmSetWindowAttribute(nint hwnd, int attribute, ref int value, int length);

    public MainWindow(Options opts)
    {
        options=opts;
        var configFile=Path.Combine(opts.Home,"library.json");
        var config=JsonSerializer.Deserialize<JsonElement>(File.ReadAllBytes(configFile));
        catalog=new Catalog(Path.Combine(opts.Home,config.GetProperty("directory").GetString()!),
            config.GetProperty("indexSha256").GetString()??throw new InvalidDataException("资源索引未签名。"));
        workspace=new Workspace(opts.Workspace);
        initial=opts.InitialFile;
        Title="ARK Architect   ·   方舟建筑工坊    "+BuildVersion;
        Background=new SolidColorBrush(Color.FromRgb(16,25,35));
        WindowStartupLocation=WindowStartupLocation.CenterScreen;
        Width=Math.Min(SystemParameters.WorkArea.Width*.94,1740);
        Height=Math.Min(SystemParameters.WorkArea.Height*.94,1080);
        MinWidth=960;MinHeight=620;
        if(opts.TestFolder!=null)
        {
            Width=1536;Height=978;ShowInTaskbar=false;
            WindowStartupLocation=WindowStartupLocation.Manual;Left=-12000;Top=50;
        }
        else if(SystemParameters.WorkArea.Width<1660)WindowState=WindowState.Maximized;
        SourceInitialized+=(_,_)=>{
            int dark=1;
            DwmSetWindowAttribute(new WindowInteropHelper(this).Handle,20,ref dark,sizeof(int));
        };
        Content=surface;
        surface.DefaultBackgroundColor=System.Drawing.Color.FromArgb(16,25,35);
        Loaded+=Start;
        Closing+=(_,e)=>{
            if(!stopped && initialized && busy>0){
                e.Cancel=true;closing=true;
            }
        };
    }

    private static bool Trusted(string address)
    {
        return Uri.TryCreate(address,UriKind.Absolute,out var uri)&&
            uri.GetLeftPart(UriPartial.Path)==EntryPoint;
    }

    private async void Start(object sender, RoutedEventArgs args)
    {
        try
        {
            var ui=Path.Combine(options.Home,"App");
            if(!File.Exists(Path.Combine(ui,"index.html")))throw new FileNotFoundException("未找到 App 目录。");
            var opts=new CoreWebView2EnvironmentOptions();
            if(options.TestFolder!=null)opts.AdditionalBrowserArguments=
                "--disable-backgrounding-occluded-windows --disable-renderer-backgrounding --disable-background-timer-throttling --force-device-scale-factor=1"+
                (options.TestPort!=0?$" --remote-debugging-address=127.0.0.1 --remote-debugging-port={options.TestPort}":"");
            var env=await CoreWebView2Environment.CreateAsync(null,options.UserData,opts);
            await surface.EnsureCoreWebView2Async(env);
            var web=Core;
            web.Settings.AreHostObjectsAllowed=false;
            web.Settings.IsWebMessageEnabled=true;
            web.Settings.IsStatusBarEnabled=false;
            web.Settings.IsZoomControlEnabled=false;
            web.Settings.AreDevToolsEnabled=options.TestFolder!=null;
            web.Settings.AreBrowserAcceleratorKeysEnabled=false;
            web.Settings.AreDefaultContextMenusEnabled=false;
            web.Settings.IsBuiltInErrorPageEnabled=false;
            web.Settings.IsSwipeNavigationEnabled=false;
            web.AddWebResourceRequestedFilter(Origin+"/*",CoreWebView2WebResourceContext.All);
            web.WebResourceRequested+=Resource;
            web.WebMessageReceived+=Message;
            web.NewWindowRequested+=(_,e)=>{
                e.Handled=true;
                if(!e.IsUserInitiated||options.TestFolder!=null||!Uri.TryCreate(e.Uri,UriKind.Absolute,out var u)
                    ||u.Scheme!="https"||!u.IsDefaultPort||u.UserInfo!=""||!(u.Host=="wikily.gg"||u.Host.EndsWith(".wikily.gg",StringComparison.Ordinal)))return;
                try{Process.Start(new ProcessStartInfo(u.AbsoluteUri){UseShellExecute=true});}catch(Exception){ /* no registered handler */ }
            };
            web.NavigationStarting+=(_,e)=>{
                if(!Trusted(e.Uri) && !e.Uri.StartsWith("blob:"+Origin+"/",StringComparison.Ordinal))e.Cancel=true;
            };
            web.PermissionRequested+=(_,e)=>{e.State=CoreWebView2PermissionState.Deny;};
            web.DownloadStarting+=Download;
            web.DocumentTitleChanged+=(_,_)=>{
                if(Trusted(web.Source))Title=web.DocumentTitle+"    ·    "+BuildVersion;
            };
            web.NavigationCompleted+=async (_,e)=>{
                if(!e.IsSuccess&&e.WebErrorStatus!=CoreWebView2WebErrorStatus.OperationCanceled)
                    options.Fail(new IOException("页面载入失败 "+e.WebErrorStatus));
                if(options.TestFolder!=null&&e.IsSuccess){
                    await Task.Delay(2800);
                    if(stopped)return;
                    try{
                        var state=await web.ExecuteScriptAsync("({url:location.href, loading:document.getElementById('loading')?.innerText, first:window.arkFirstPaint, assets:window.arkAssets?.stats(), state:document.readyState, visibility:document.visibilityState})");
                        if(!stopped)File.WriteAllText(Path.Combine(options.TestFolder,"navigation.json"),state);
                    }catch(Exception) { }
                }
            };
            web.ProcessFailed+=(_,e)=>{
                if(!stopped&&e.ProcessFailedKind==CoreWebView2ProcessFailedKind.RenderProcessExited)
                {
                    if(options.TestFolder!=null)options.Fail(new IOException("渲染进程退出。"));
                    else if(MessageBox.Show("三维渲染进程已退出。从本机草稿重新打开吗？","ARK Architect",
                        MessageBoxButton.YesNo)==MessageBoxResult.Yes)web.Reload();
                }
            };
            initialized=true;
            web.Navigate(EntryPoint+options.Entry);
            surface.Focus();
        }
        catch(Exception e){options.Fail(e);Application.Current.Shutdown(1);}
    }

    private async void Resource(object? sender,CoreWebView2WebResourceRequestedEventArgs e)
    {
        var hold=e.GetDeferral();
        try
        {
            var url=new Uri(e.Request.Uri);
            if(e.Request.Method!="GET"||url.GetLeftPart(UriPartial.Authority)!=Origin)throw new InvalidDataException();
            Catalog.Payload part;
            if(url.AbsolutePath.StartsWith("/assets/",StringComparison.Ordinal)){
                var key=url.AbsolutePath["/assets/".Length..];
                if(url.Query!="")throw new InvalidDataException();
                part=await Task.Run(()=>catalog.Read(key));
            }else{
                var mime=url.AbsolutePath switch {
                    "/index.html"=>"text/html; charset=utf-8", "/viewer.html" or "/licenses.txt"=>"text/plain; charset=utf-8",
                    "/bootstrap.js" or "/editor.js" or "/viewer.js"=>"text/javascript; charset=utf-8",
                    "/styles.css"=>"text/css; charset=utf-8", _=>throw new FileNotFoundException()
                };
                var content=await File.ReadAllBytesAsync(Path.Combine(options.Home,"App",url.AbsolutePath[1..]));
                part=new Catalog.Payload(content,mime);
            }
            if(!stopped)e.Response=Core.Environment.CreateWebResourceResponse(new MemoryStream(part.Data,false),
                200,"OK","Content-Type: "+part.Mime+"\r\nContent-Length: "+part.Data.Length+
                "\r\nX-Content-Type-Options: nosniff\r\nCache-Control: no-store");
        }
        catch(Exception problem)
        {
            if(options.TestFolder!=null)File.AppendAllText(Path.Combine(options.TestFolder,"requests.txt"),problem+"\n");
            if(!stopped)e.Response=Core.Environment.CreateWebResourceResponse(
                Stream.Null,404,"Missing or corrupt resource","Cache-Control: no-store");
        }
        finally {if(!stopped)hold.Complete();}
    }

    private void Download(object? sender,CoreWebView2DownloadStartingEventArgs e)
    {
        if(!Trusted(Core.Source)){e.Cancel=true;return;}
        var suggested=Path.GetFileName(e.ResultFilePath);
        var ext=Path.GetExtension(suggested).ToLowerInvariant();
        if(ext is not (".json" or ".zip" or ".csv" or ".png" or ".arkwork" or ".html" or ".txt" or ".template"))
        { e.Cancel=true;return; }
        if(options.TestFolder!=null)
        {
            var dir=Directory.CreateDirectory(Path.Combine(options.TestFolder,"downloads"));
            e.ResultFilePath=Path.Combine(dir.FullName,Guid.NewGuid().ToString("N")[..8]+"-"+suggested);
            e.Handled=true;
            return;
        }
        var hold=e.GetDeferral();
        Dispatcher.BeginInvoke(new Action(()=>{
            try{
                var dialog=new SaveFileDialog { FileName=suggested, DefaultExt=ext, Filter="方舟建筑工坊 (*"+ext+")|*"+ext, OverwritePrompt=true };
                if(dialog.ShowDialog(this)==true){e.ResultFilePath=dialog.FileName;e.Handled=true;}
                else e.Cancel=true;
            }finally{hold.Complete();}
        }));
    }

    public void Dispose()
    {
        stopped=true;
        surface.Dispose();
        workspace.Dispose(); catalog.Dispose();
    }
}
