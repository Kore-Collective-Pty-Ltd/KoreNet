using System.Text.Json;
using System.Text.Json.Serialization;

namespace KoreNet.Common.Core.Serialization;

/// <summary>Standard JSON serialization options for the Kore ecosystem.</summary>
public static class JsonDefaults
{
    public static readonly JsonSerializerOptions Options;

    static JsonDefaults()
    {
        Options = new JsonSerializerOptions
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            WriteIndented = false,
            DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull,
            PropertyNameCaseInsensitive = true,
            Converters = { new JsonStringEnumConverter(JsonNamingPolicy.CamelCase) }
        };
        Options.MakeReadOnly();
    }

    public static string Serialize<T>(T value) => JsonSerializer.Serialize(value, Options);
    public static T? Deserialize<T>(string json) => JsonSerializer.Deserialize<T>(json, Options);
}
