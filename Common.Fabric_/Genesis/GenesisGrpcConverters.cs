using Grpc.Core;
using Common.Fabric.Genesis.Grpc;

namespace Common.Fabric.Genesis;

/// <summary>
/// Conversions between the genesis.proto wire types and the Genesis domain types.
/// </summary>
internal static class GenesisProtoConvert
{
    private const long NanosPerUnit = 1_000_000_000;

    /// <summary>Exact decimal round-trip: units carries the integral part, nanos the 9-digit fraction.</summary>
    public static DecimalValue ToProto(decimal value)
    {
        var units = decimal.Truncate(value);
        var nanos = (int)decimal.Truncate((value - units) * NanosPerUnit);
        return new DecimalValue { Units = (long)units, Nanos = nanos };
    }

    public static DecimalValue? ToProtoNullable(decimal? value) => value.HasValue ? ToProto(value.Value) : null;

    public static decimal ToDecimal(DecimalValue? value) =>
        value is null ? 0m : value.Units + (decimal)value.Nanos / NanosPerUnit;

    public static decimal? ToDecimalNullable(DecimalValue? value) => value is null ? null : ToDecimal(value);

    public static Timestamp ToProto(DateTime value)
    {
        var utc = value.Kind == DateTimeKind.Utc ? value : value.ToUniversalTime();
        var offset = new DateTimeOffset(utc);
        return new Timestamp
        {
            Seconds = offset.ToUnixTimeSeconds(),
            Nanos = (int)(utc.Ticks % TimeSpan.TicksPerSecond) * 100
        };
    }

    public static Timestamp? ToProtoNullable(DateTime? value) => value.HasValue ? ToProto(value.Value) : null;

    public static DateTime ToDateTime(Timestamp? value) =>
        value is null
            ? default
            : DateTimeOffset.FromUnixTimeSeconds(value.Seconds).UtcDateTime.AddTicks(value.Nanos / 100);

    public static DateTime? ToDateTimeNullable(Timestamp? value) => value is null ? null : ToDateTime(value);

    public static long ToSeconds(TimeSpan? value) => value.HasValue ? (long)value.Value.TotalSeconds : 0L;

    /// <summary>
    /// Proto carries these as free-text; an unparseable value is a caller error, not a default.
    /// </summary>
    public static TEnum ParseEnum<TEnum>(string? value, string fieldName) where TEnum : struct, Enum
    {
        if (string.IsNullOrWhiteSpace(value))
            throw new RpcException(new Status(StatusCode.InvalidArgument, $"{fieldName} is required."));
        if (!Enum.TryParse<TEnum>(value, ignoreCase: true, out var parsed) || !Enum.IsDefined(typeof(TEnum), parsed))
            throw new RpcException(new Status(StatusCode.InvalidArgument,
                $"{fieldName} '{value}' is not a valid {typeof(TEnum).Name}. Expected one of: {string.Join(", ", Enum.GetNames(typeof(TEnum)))}."));
        return parsed;
    }

    public static string Str(string? value) => value ?? string.Empty;

    public static Dictionary<string, object> ToObjectMap(IDictionary<string, string> source) =>
        source.ToDictionary(kv => kv.Key, kv => (object)kv.Value);

    public static Dictionary<string, string> ToStringMap(IDictionary<string, object> source) =>
        source.ToDictionary(kv => kv.Key, kv => kv.Value?.ToString() ?? string.Empty);
}
