using System.Buffers.Binary;
using CUE4Parse.UE4.Assets;
using CUE4Parse.UE4.Assets.Exports.Nanite;
using CUE4Parse.UE4.Assets.Readers;
using CUE4Parse.UE4.Assets.Utils;
using CUE4Parse.UE4.Readers;
using CUE4Parse.UE4.Versions;

/// <summary>Recover the missing flower cards from the locally installed Trees mesh.
/// Its sole conventional LOD contains only bark. The two output streams hold
/// interleaved XYZ, normal, UV0 (8 little-endian floats) and uint32 triangles.
/// </summary>
internal static class FlowerMesh
{
    private const string Package = "/Trees/vegetation/arbrefleuri/rose/rose";

    // An Unreal Nanite root fixup starts with NF. Validate the adjoining
    // streaming state table and every bulk page before passing it to CUE4Parse.
    private static int FindResources(ReadOnlySpan<byte> asset, ReadOnlySpan<byte> bulk)
    {
        const int stateStride = 20;
        for (int root = 14; root + 8 <= asset.Length; root++)
        {
            if (asset[root] != 'N' || asset[root + 1] != 'F') continue;
            int rootBytes = BinaryPrimitives.ReadInt32LittleEndian(asset[(root - 4)..]);
            if (rootBytes < 16 || rootBytes > asset.Length - root - 4) continue;
            int table = root + rootBytes + 4;
            int count = BinaryPrimitives.ReadInt32LittleEndian(asset[(table - 4)..]);
            if (count < 2 || count > (asset.Length - table) / stateStride) continue;
            if (BinaryPrimitives.ReadInt32LittleEndian(asset[table..]) != 0 ||
                BinaryPrimitives.ReadInt32LittleEndian(asset[(table + 4)..]) != rootBytes) continue;
            int end = 0;
            int page = 1;
            for (; page < count; page++)
            {
                var record = asset[(table + page * stateStride)..];
                int offset = BinaryPrimitives.ReadInt32LittleEndian(record);
                int size = BinaryPrimitives.ReadInt32LittleEndian(record[4..]);
                if (offset != end || size < 16 || size > bulk.Length - offset ||
                    bulk[offset] != 'N' || bulk[offset + 1] != 'F') break;
                end += size;
            }
            // FStripDataFlags, resource flags, bulk-map index and root array length.
            if (page == count) return root - 14;
        }
        throw new InvalidDataException("No validated flower Nanite page table");
    }

    internal static void Collect(IPackage pkg, VersionContainer versions, byte[] asset, byte[] bulk, string stem)
    {
        if (!string.Equals(pkg.Name, Package, StringComparison.OrdinalIgnoreCase))
            throw new ArgumentException("Expected the Trees pink tree mesh", nameof(pkg));
        int start = FindResources(asset, bulk);
        var provider = pkg.Provider ?? throw new InvalidDataException("Missing local mesh provider");
        using var main = new FAssetArchive(new FByteArchive("rose.uasset", asset, versions), pkg);
        using var stream = new FAssetArchive(new FByteArchive("rose.ubulk", bulk, versions), pkg);
        main.AddPayload(PayloadType.UBULK, stream);
        main.Position = start;
        // The indexer ordinarily skips Nanite data. Only this mesh needs it.
        bool original = provider.ReadNaniteData;
        try
        {
            provider.ReadNaniteData = true;
            var resources = new FNaniteResources(main);
            resources.LoadAllPages();
            var pages = resources.LoadedPages;
            if (pages is null || pages.Length != resources.PageStreamingStates.Length ||
                pages.Any(p => p?.Clusters is null) || pages.Sum(p => p!.Clusters!.Length) != resources.NumClusters)
                throw new InvalidDataException("Incomplete flower cluster data");

            using var vertices = new MemoryStream();
            using var triangles = new MemoryStream();
            using var verts = new BinaryWriter(vertices);
            using var tris = new BinaryWriter(triangles);
            uint total = 0;
            foreach (var page in pages)
            foreach (var cluster in page!.Clusters!)
            {
                if (cluster.LODError != 0) continue;
                total = checked(total + cluster.NumTris);
                if (cluster.NumTris == 0 || cluster.GetMaterialIndex(0) != 1) continue;
                if (cluster.Vertices is null || cluster.TriIndices is null ||
                    cluster.Vertices.Length != cluster.NumVerts || cluster.TriIndices.Length != cluster.NumTris)
                    throw new InvalidDataException("Incomplete flower geometry");
                uint first = checked((uint)(vertices.Position / 32));
                foreach (var v in cluster.Vertices)
                {
                    if (v?.Attributes?.UVs is not { Length: > 0 } coords)
                        throw new InvalidDataException("Missing flower UV0");
                    var p = v.Pos;
                    var n = v.Attributes.Normal;
                    var uv = coords[0];
                    if (!float.IsFinite((float)(p.X + p.Y + p.Z + n.X + n.Y + n.Z + uv.X + uv.Y)))
                        throw new InvalidDataException("Invalid flower vertex");
                    verts.Write((float)p.X); verts.Write((float)p.Y); verts.Write((float)p.Z);
                    verts.Write((float)n.X); verts.Write((float)n.Y); verts.Write((float)n.Z);
                    verts.Write((float)uv.X); verts.Write((float)uv.Y);
                }
                for (uint t = 0; t < cluster.NumTris; t++)
                {
                    var tri = cluster.TriIndices[t];
                    if (cluster.GetMaterialIndex(t) != 1 || tri.X >= cluster.NumVerts ||
                        tri.Y >= cluster.NumVerts || tri.Z >= cluster.NumVerts)
                        throw new InvalidDataException("Unexpected flower material or index");
                    tris.Write(first + tri.X); tris.Write(first + tri.Y); tris.Write(first + tri.Z);
                }
            }
            if (total != resources.NumInputTriangles || triangles.Length == 0)
                throw new InvalidDataException("Incomplete detailed flower mesh");
            Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(stem))!);
            File.WriteAllBytes(stem + ".verts.part", vertices.ToArray());
            File.WriteAllBytes(stem + ".tris.part", triangles.ToArray());
            File.Move(stem + ".verts.part", stem + ".verts", true);
            File.Move(stem + ".tris.part", stem + ".tris", true);
        }
        finally
        {
            provider.ReadNaniteData = original;
        }
    }
}
