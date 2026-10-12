using System.Data;
using System.Runtime.CompilerServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreNet.Common.Persistence;
using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Registry;

namespace KoreNet.Ksscp.Persistence;

public sealed class MssqlKsscpRegistry<T> : IKsscpRegistry<T>
{
    private sealed record ReadVersion(long Version);
    private readonly ConditionalWeakTable<object, ReadVersion> _versions = new();
    private readonly string _connectionString;
    private readonly Guid _tenantId;
    private readonly IKsscpEventSink _events;
    private readonly string _eventType;
    public string Name { get; }

    public MssqlKsscpRegistry(string name, string connectionString, Guid tenantId,
        IKsscpEventSink events, string? eventType = null)
    {
        if (string.IsNullOrWhiteSpace(name) || name.Length > 128 ||
            string.IsNullOrWhiteSpace(connectionString) || tenantId == Guid.Empty)
            throw new ArgumentException("KSSCP requires a bounded registry name, SQL connection and tenant.");
        Name = name;
        _connectionString = connectionString;
        _tenantId = tenantId;
        _events = events;
        _eventType = eventType ?? $"KRPT.REGISTRY.{name.ToUpperInvariant()}_CHANGED";
    }

    private T? Decode(string payload, long version)
    {
        var record = JsonSerializer.Deserialize<T>(payload, KsscpJson.Options);
        if (record is object instance && !typeof(T).IsValueType)
            _versions.Add(instance, new ReadVersion(version));
        return record;
    }

    public async Task<T?> GetAsync(string id, CancellationToken ct = default)
    {
        await using var conn = KoreDb.Create(_connectionString, KoreDb.SqlServer);
        await conn.OpenAsync(ct);
        await using var cmd = conn.Command("SELECT payload,version FROM ksscp.Registry WHERE tenant_id=@t AND registry=@r AND id=@i");
        cmd.AddParam("t", _tenantId);
        cmd.AddParam("r", Name);
        cmd.AddParam("i", id);
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        return await reader.ReadAsync(ct) ? Decode(reader.GetString(0), reader.GetInt64(1)) : default;
    }

    public async Task<IReadOnlyList<T>> ListAsync(CancellationToken ct = default)
    {
        await using var conn = KoreDb.Create(_connectionString, KoreDb.SqlServer);
        await conn.OpenAsync(ct);
        await using var cmd = conn.Command("SELECT payload,version FROM ksscp.Registry WHERE tenant_id=@t AND registry=@r ORDER BY id");
        cmd.AddParam("t", _tenantId);
        cmd.AddParam("r", Name);
        var results = new List<T>();
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        while (await reader.ReadAsync(ct))
        {
            var item = Decode(reader.GetString(0), reader.GetInt64(1));
            if (item is not null) results.Add(item);
        }
        return results;
    }

    public Task PutAsync(string id, T record, string correlationId, CancellationToken ct = default)
    {
        var expected = record is object instance && _versions.TryGetValue(instance, out var read)
            ? read.Version : 0;
        return PutVersionedAsync(id, record, expected, correlationId, correlationId, ct);
    }

    public async Task PutVersionedAsync(string id, T record, long expectedVersion,
        string operationId, string correlationId, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(id) || id.Length > 256 || expectedVersion < 0 ||
            string.IsNullOrWhiteSpace(operationId) || operationId.Length > 128 ||
            string.IsNullOrWhiteSpace(correlationId) || correlationId.Length > 256)
            throw new ArgumentException("KSSCP write requires identity, version, operation and correlation.");
        var payload = JsonSerializer.Serialize(record, KsscpJson.Options);
        var hash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(payload)));
        try
        {
            await using var conn = KoreDb.Create(_connectionString, KoreDb.SqlServer);
            await conn.OpenAsync(ct);
            await using var tx = await conn.BeginTransactionAsync(IsolationLevel.Serializable, ct);
            await using var prior = conn.Command("SELECT id,payload_hash FROM ksscp.RegistryHistory WITH (UPDLOCK,HOLDLOCK) WHERE tenant_id=@t AND registry=@r AND operation_id=@o", tx);
            prior.AddParam("t", _tenantId); prior.AddParam("r", Name); prior.AddParam("o", operationId);
            var duplicate = false;
            await using (var reader = await prior.ExecuteReaderAsync(ct))
            {
                if (await reader.ReadAsync(ct))
                {
                    if (reader.GetString(0) != id || reader.GetString(1) != hash)
                        throw new InvalidOperationException("KSSCP operation ID reused with different content.");
                    duplicate = true;
                }
            }
            if (!duplicate)
            {
                await using var write = conn.Command("""
                    DECLARE @current bigint;
                    SELECT @current=version FROM ksscp.Registry WITH (UPDLOCK,HOLDLOCK)
                    WHERE tenant_id=@t AND registry=@r AND id=@i;
                    IF COALESCE(@current,0)<>@v THROW 51001,'Stale KSSCP registry version',1;
                    IF @current IS NULL
                        INSERT ksscp.Registry(tenant_id,registry,id,payload,version) VALUES(@t,@r,@i,@p,1);
                    ELSE
                        UPDATE ksscp.Registry SET payload=@p,version=@v+1
                        WHERE tenant_id=@t AND registry=@r AND id=@i AND version=@v;
                    INSERT ksscp.RegistryHistory(tenant_id,registry,id,version,operation_id,correlation_id,payload_hash,payload)
                    VALUES(@t,@r,@i,@v+1,@o,@c,@h,@p);
                    """, tx);
                write.AddParam("t", _tenantId); write.AddParam("r", Name); write.AddParam("i", id);
                write.AddParam("v", expectedVersion); write.AddParam("p", payload); write.AddParam("o", operationId);
                write.AddParam("c", correlationId); write.AddParam("h", hash);
                await write.ExecuteNonQueryAsync(ct);
            }
            await tx.CommitAsync(ct);
            await _events.EmitAsync(new KsscpEvent
            {
                EventType = _eventType, CorrelationId = correlationId, TimestampUtc = DateTimeOffset.UtcNow,
                Attributes = new Dictionary<string, string>
                {
                    ["registry"] = Name, ["recordId"] = id, ["tenantId"] = _tenantId.ToString(),
                    ["operationId"] = operationId, ["duplicate"] = duplicate.ToString()
                }
            }, ct);
        }
        catch
        {
            await _events.EmitAsync(new KsscpEvent
            {
                EventType = "KRPT.REGISTRY.SQL_WRITE_FAILED", CorrelationId = correlationId,
                TimestampUtc = DateTimeOffset.UtcNow,
                Attributes = new Dictionary<string, string> { ["registry"] = Name, ["tenantId"] = _tenantId.ToString() }
            }, CancellationToken.None);
            throw;
        }
    }
}