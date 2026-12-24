using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

/// Read UE 5.8 cooked parameter tables without evaluating the shader or Blueprint.
/// Defaults, instance values and explicit static switches stay separate so an
/// inherited instance value cannot be replaced by a child's cached graph default.
static class MaterialParameters
{
    public const int Schema=1;

    public static bool Current(string file,string path)
    {
        try {
            var meta=JObject.Parse(File.ReadAllText(file));
            return (string?)meta["path"]==path && meta["parameterSchema"]?.Type==JTokenType.Integer &&
                (long)meta["parameterSchema"]! == Schema && meta["switches"] is JObject &&
                meta["defaults"] is JObject d && d["Scalar"] is JObject && d["Vector"] is JObject &&
                d["Texture"] is JObject && d["StaticSwitch"] is JObject;
        } catch (JsonException) {return false;}
    }

    // A material-layer parameter can legally have the same name as a global
    // parameter. Only the latter can be represented by a name-only lookup.
    static string? Name(JToken? parameter)
    {
        if(parameter is not JObject info || (string?)info["Association"]!="GlobalParameter" ||
           info["Name"]?.Type!=JTokenType.String)return null;
        return (string?)info["Name"];
    }

    public static JObject Switches(JObject properties)
    {
        var switches=new JObject();
        if(properties["StaticParametersRuntime"] is JObject runtime &&
           runtime["StaticSwitchParameters"] is JArray entries)
            foreach(var entry in entries.OfType<JObject>())
                if(Name(entry["ParameterInfo"]) is { Length: >0 } key &&
                   entry["bOverride"]?.Value<bool>()==true && entry["Value"]?.Type==JTokenType.Boolean)
                    switches[key]=entry["Value"];
        return switches;
    }

    static bool Finite(JToken? v) => v?.Type is JTokenType.Integer or JTokenType.Float && double.IsFinite(v.Value<double>());

    public static JObject Defaults(JObject record)
    {
        var cache=record["CachedExpressionData"] as JObject;
        JObject Read(string suffix,string kind)
        {
            var table=new JObject();
            if(cache?["RuntimeEntries"+suffix] is not JObject entry ||
               entry["ParameterInfoSet"] is not JArray names || cache[kind+"Values"] is not JArray values ||
               names.Count!=values.Count)return table;
            for(int i=0;i<names.Count;i++){
                if(Name(names[i]) is not { Length: >0 } key)continue;
                var value=values[i];
                switch(kind){
                    case "Scalar" when Finite(value):
                    case "StaticSwitch" when value.Type==JTokenType.Boolean:
                        table[key]=value;
                        break;
                    case "Vector" when value is JObject v && Finite(v["R"]) && Finite(v["G"]) && Finite(v["B"]) && Finite(v["A"]):
                        table[key]=new JArray(v["R"]!,v["G"]!,v["B"]!,v["A"]!);
                        break;
                    case "Texture" when value is JObject texture:
                        var path=(string?)texture["AssetPathName"]??(string?)texture["ObjectPath"];
                        if(path?.StartsWith('/')==true)table[key]=path.Split('.',2)[0];
                        break;
                }
            }
            return table;
        }
        // RuntimeEntries is indexed by EMaterialParameterType, not compacted
        // by the number of populated parameter families.
        return new JObject {
            ["Scalar"]=Read("","Scalar"), ["Vector"]=Read("[1]","Vector"),
            ["Texture"]=Read("[3]","Texture"), ["StaticSwitch"]=Read("[8]","StaticSwitch")
        };
    }
}
