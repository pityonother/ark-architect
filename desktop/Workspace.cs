using System.IO;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace ArkArchitect;

// The renderer can only exchange named workspaces and validated .arkwork documents.
// Settings and version history stay outside the immutable resource library.
internal sealed class Workspace : IDisposable
{
    private const int Limit = 64 * 1024 * 1024;
    private readonly SqliteConnection db;
    public string Folder { get; }
    public Workspace(string folder)
    {
        Folder=Path.GetFullPath(folder);
        Directory.CreateDirectory(Folder);
        db=new SqliteConnection(new SqliteConnectionStringBuilder {
            DataSource=Path.Combine(Folder,"workspace.db"),Pooling=false
        }.ToString());
        db.Open();
        using var setup=db.CreateCommand();
        setup.CommandText="""
            PRAGMA trusted_schema=OFF;
            PRAGMA journal_mode=WAL;
            PRAGMA synchronous=FULL;
            CREATE TABLE IF NOT EXISTS versions(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                scope TEXT NOT NULL, title TEXT NOT NULL,
                pieces INTEGER NOT NULL, stamp TEXT NOT NULL, kind TEXT NOT NULL,
                checksum TEXT NOT NULL, body BLOB NOT NULL);
            CREATE INDEX IF NOT EXISTS recent ON versions(scope, id DESC);
            CREATE INDEX IF NOT EXISTS dedup ON versions(scope, checksum);
            CREATE TABLE IF NOT EXISTS current(scope TEXT PRIMARY KEY, version INTEGER NOT NULL);
            """;
        setup.ExecuteNonQuery();
    }

    private static string Scope(string scope) => scope is "home" or "gallery" or "garden" or "collection" ? scope :
        throw new InvalidDataException("未知工作区。");
    private static string Checksum(byte[] bytes)=>Convert.ToHexStringLower(SHA256.HashData(bytes));
    public long Save(string scope, string text, string kind)
    {
        scope=Scope(scope);
        if (kind is not ("snapshot" or "draft" or "import")) throw new InvalidDataException("不支持的保存方式。");
        byte[] raw=Encoding.UTF8.GetBytes(text);
        if (raw.Length > Limit) throw new InvalidDataException("此工程超过 64 MiB，请另存文件。");
        using var doc=JsonDocument.Parse(raw);
        var obj=doc.RootElement;
        if(obj.GetProperty("arkArchitect").GetInt32()!=1 || obj.GetProperty("locked").ValueKind!=JsonValueKind.Array)
            throw new InvalidDataException("不支持的工程版本。");
        using var template=JsonDocument.Parse(obj.GetProperty("templateText").GetString()??"");
        var project=template.RootElement;
        var title=project.TryGetProperty("name",out var name)?name.GetString()??"":"";
        if (string.IsNullOrWhiteSpace(title)) title="未命名建筑";
        var count=project.GetProperty("entries").GetArrayLength();
        var hash=Checksum(raw);
        using var tx=db.BeginTransaction();
        using var cmd=db.CreateCommand();
        cmd.Transaction=tx;
        cmd.Parameters.AddWithValue("$scope",scope);
        cmd.Parameters.AddWithValue("$digest",hash);
        cmd.CommandText="SELECT id FROM versions WHERE scope=$scope AND checksum=$digest ORDER BY id DESC LIMIT 1";
        var result=cmd.ExecuteScalar();
        long id;
        if(result is long existing)
        {
            id=existing;
            if(kind!="draft"){
                cmd.CommandText="""
                    UPDATE versions SET kind=$kind WHERE id=$existing
                        AND (kind='draft' OR (kind='import' AND $kind='snapshot'))
                    """;
                cmd.Parameters.AddWithValue("$existing",existing);
                cmd.Parameters.AddWithValue("$kind",kind);
                cmd.ExecuteNonQuery();
            }
        }
        else
        {
            using var packed=new MemoryStream();
            using(var gz=new GZipStream(packed,CompressionLevel.Fastest,true))gz.Write(raw);
            cmd.CommandText="""
                INSERT INTO versions(scope,title,pieces,stamp,kind,checksum,body)
                VALUES($scope,$title,$count,$time,$kind,$digest,$data);
                SELECT last_insert_rowid();
                """;
            cmd.Parameters.AddWithValue("$title",title[..Math.Min(title.Length,256)]);
            cmd.Parameters.AddWithValue("$count",count);
            cmd.Parameters.AddWithValue("$time",DateTimeOffset.UtcNow.ToString("O"));
            cmd.Parameters.AddWithValue("$kind",kind);
            cmd.Parameters.AddWithValue("$data",packed.ToArray());
            id=(long)cmd.ExecuteScalar()!;
        }
        if(kind!="import")
        {
            cmd.CommandText="""
                INSERT INTO current(scope,version) VALUES($scope,$id)
                ON CONFLICT(scope) DO UPDATE SET version=excluded.version
                """;
            cmd.Parameters.AddWithValue("$id",id);
            cmd.ExecuteNonQuery();
        }
        // Imports and explicit checkpoints are never expired. Keep the last 24
        // autosaves per design, as well as the active one even after Undo.
        cmd.CommandText="""
            DELETE FROM versions WHERE id IN (
              SELECT id FROM versions WHERE scope=$scope AND title=$label AND kind='draft'
              ORDER BY id DESC LIMIT -1 OFFSET 24)
            AND id NOT IN (SELECT version FROM current)
            """;
        cmd.Parameters.AddWithValue("$label",title[..Math.Min(title.Length,256)]);
        cmd.ExecuteNonQuery();
        tx.Commit();
        return id;
    }

    public object Recent(string scope, int start)
    {
        using var cmd=db.CreateCommand();
        cmd.CommandText="""
            SELECT v.id,v.title,v.pieces,v.stamp,v.kind,coalesce(v.id=c.version,0)
            FROM versions v LEFT JOIN current c ON v.scope=c.scope
            WHERE v.scope=$s ORDER BY v.id DESC LIMIT 31 OFFSET $offset
            """;
        cmd.Parameters.AddWithValue("$s",Scope(scope));
        cmd.Parameters.AddWithValue("$offset",Math.Max(0,start));
        var rows=new List<object>();
        using var r=cmd.ExecuteReader();
        while(r.Read())rows.Add(new{id=r.GetInt64(0),title=r.GetString(1),pieces=r.GetInt32(2),
            time=r.GetString(3),kind=r.GetString(4),active=r.GetBoolean(5)});
        return rows;
    }

    public string? Read(string scope, long id)
    {
        using var cmd=db.CreateCommand();
        cmd.CommandText="""
            SELECT checksum,body FROM versions WHERE scope=$s AND
                id=CASE WHEN $id=0 THEN (SELECT version FROM current WHERE scope=$s) ELSE $id END
            """;
        cmd.Parameters.AddWithValue("$s",Scope(scope));cmd.Parameters.AddWithValue("$id",id);
        using var r=cmd.ExecuteReader();
        if(!r.Read())return id==0?null:throw new FileNotFoundException("没有找到该版本。");
        using var stream=new MemoryStream((byte[])r[1]);
        using var decoder=new GZipStream(stream,CompressionMode.Decompress);
        using var output=new MemoryStream();
        var buffer=new byte[65536];
        int size;
        while((size=decoder.Read(buffer))>0){
            if(output.Length+size>Limit)throw new InvalidDataException("历史数据过大。");
            output.Write(buffer,0,size);
        }
        var bytes=output.ToArray();
        if(Checksum(bytes)!=r.GetString(0))throw new InvalidDataException("工程副本校验失败。");
        return Encoding.UTF8.GetString(bytes);
    }
    public void Dispose()=>db.Dispose();
}
