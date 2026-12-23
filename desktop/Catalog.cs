using System.IO;
using System.Security.Cryptography;
using System.Text.Json;
using System.Collections.Concurrent;
using Microsoft.Data.Sqlite;
using Microsoft.Win32.SafeHandles;

namespace ArkArchitect;

internal sealed class Catalog : IDisposable
{
    internal const int Schema = 2;
    private readonly SafeFileHandle pack;
    private readonly SqliteConnection db;
    private readonly SqliteCommand lookup;
    private readonly ConcurrentDictionary<string, (string Kind, int Size)> accessed = new();
    private long readBytes;
    private int requests;
    private int errors;
    public JsonElement Summary { get; }
    public string Folder { get; }
    public string Revision { get; }
    private sealed record Location(long Offset, int Size, string Digest, string Type, string Kind);
    internal sealed record Payload(byte[] Data, string Mime);

    public Catalog(string folder, string? catalogHash = null)
    {
        Folder = Path.GetFullPath(folder);
        var path = Path.Combine(Folder, "catalog.db");
        if (!File.Exists(path)) throw new FileNotFoundException("找不到本机资源索引。请检查 library.json 与资源目录。", path);
        using var index = File.OpenRead(path);
        Revision = Convert.ToHexStringLower(SHA256.HashData(index));
        if (catalogHash != null && Revision != catalogHash)
            throw new InvalidDataException("资源索引校验失败，请恢复匹配的索引与资源包。");
        db = new SqliteConnection(new SqliteConnectionStringBuilder {
            DataSource = path, Mode = SqliteOpenMode.ReadOnly, Pooling = false
        }.ToString());
        db.Open();
        using var meta = db.CreateCommand();
        meta.CommandText = "PRAGMA trusted_schema=OFF; PRAGMA query_only=ON; SELECT value FROM metadata WHERE name='summary'";
        Summary = JsonSerializer.Deserialize<JsonElement>((string?)meta.ExecuteScalar() ?? "{}");
        if (Summary.GetProperty("schema").GetInt32() != Schema)
            throw new InvalidDataException("资源索引版本不匹配。");
        pack = File.OpenHandle(Path.Combine(Folder, "resources.pack"), FileMode.Open, FileAccess.Read, FileShare.Read, FileOptions.RandomAccess);
        if (RandomAccess.GetLength(pack) != Summary.GetProperty("bytes").GetInt64())
            throw new InvalidDataException("资源包长度与索引不符。请恢复配套的 resources.pack。");
        lookup = db.CreateCommand();
        lookup.CommandText = """
            SELECT o.offset,o.size,o.sha,a.mime,a.kind
            FROM assets a JOIN objects o ON a.sha=o.sha WHERE a.id=$id
            """;
        lookup.Parameters.Add("$id", SqliteType.Text);
        lookup.Prepare();
    }

    private Location Locate(string key)
    {
        if (key.Length is <1 or >130 || key.Any(c=>!(char.IsAsciiLetterOrDigit(c) || c is '-' or '_' or '.')))
            throw new InvalidDataException("无效的资源编号。");
        lock (lookup)
        {
            lookup.Parameters[0].Value = key;
            using var row = lookup.ExecuteReader();
            if (!row.Read()) throw new FileNotFoundException("缺少资源 " + key);
            var result = new Location(row.GetInt64(0), row.GetInt32(1), row.GetString(2), row.GetString(3), row.GetString(4));
            if (result.Size is <=0 or >64*1024*1024 || result.Offset < 0 ||
                result.Offset > RandomAccess.GetLength(pack) - result.Size ||
                result.Type is not ("application/octet-stream" or "image/webp" or "image/png" or "image/jpeg" or "image/avif" or "image/gif"))
                throw new InvalidDataException("资源索引越界或类型不支持。");
            return result;
        }
    }

    public Payload Read(string key)
    {
        try
        {
            var part = Locate(key);
            var bytes = GC.AllocateUninitializedArray<byte>(part.Size);
            for (int i = 0; i < bytes.Length;)
            {
                var n = RandomAccess.Read(pack, bytes.AsSpan(i), part.Offset + i);
                if (n == 0) throw new EndOfStreamException("资源包读取不完整。");
                i += n;
            }
            if (Convert.ToHexStringLower(SHA256.HashData(bytes)) != part.Digest)
                throw new InvalidDataException("资源校验失败 " + key);
            accessed.TryAdd(key,(part.Kind,bytes.Length));
            Interlocked.Increment(ref requests);
            Interlocked.Add(ref readBytes,bytes.Length);
            return new Payload(bytes,part.Type);
        }
        catch { Interlocked.Increment(ref errors); throw; }
    }

    public object Stats()
    {
        var groups = accessed.ToArray().GroupBy(x=>x.Value.Kind).ToDictionary(g=>g.Key,g=>new {
            count=g.Count(),bytes=g.Sum(x=>(long)x.Value.Size)
        });
        return new { summary=Summary, revision=Revision, requests, readBytes, errors, groups };
    }
    public void Dispose()
    {
        lock(lookup) { lookup.Dispose(); db.Dispose(); pack.Dispose(); }
    }
}
