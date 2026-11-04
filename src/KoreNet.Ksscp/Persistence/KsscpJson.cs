using System.Text.Json;
using System.Text.Json.Serialization;

namespace KoreNet.Ksscp.Persistence;

/// <summary>
/// Shared JSON options for KSSCP persistence and manifest exchange. Domain
/// records expose <see cref="IReadOnlySet{T}"/> which System.Text.Json cannot
/// materialise — this converter round-trips them through <see cref="HashSet{T}"/>.
/// </summary>
public static class KsscpJson
{
    public static readonly JsonSerializerOptions Options = new()
    {
        WriteIndented = false,
        Converters = { new ReadOnlyStringSetConverter() }
    };

    public static readonly JsonSerializerOptions Indented = new(Options)
    {
        WriteIndented = true
    };
}

public sealed class ReadOnlyStringSetConverter : JsonConverter<IReadOnlySet<string>>
{
    public override IReadOnlySet<string> Read(
        ref Utf8JsonReader reader, Type typeToConvert, JsonSerializerOptions options)
    {
        var items = JsonSerializer.Deserialize<List<string>>(ref reader, options);
        return items is null ? new HashSet<string>() : new HashSet<string>(items);
    }

    public override void Write(
        Utf8JsonWriter writer, IReadOnlySet<string> value, JsonSerializerOptions options)
        => JsonSerializer.Serialize(writer, value.ToList(), options);
}
