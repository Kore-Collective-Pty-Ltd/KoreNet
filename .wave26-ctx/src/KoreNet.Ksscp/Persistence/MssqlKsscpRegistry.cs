using System.Data;
using System.Data.Common;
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
    private sealed record ReadVersion(string Id, long Version);
    private readonly ConditionalWeakTable<object, ReadVersion> _versions = new();
    private readonly string _connectionString;
    private readonly Guid _tenantId;
    private readonly IKsscpEventSink _events;
    private readonly string _eventType;
    public string Name { get; }

    public MssqlKsscpRegistry(string name, string connectionString, Guid tenantId,
        IKsscpEventSink events, string? eventType = null)
    {
        if (string.IsNullOrWhiteSpace(name) || name.Length > 128 || name.Any(character => character > 127) ||
            string.IsNullOrWhiteSpace(connectionString) || tenantId == Guid.Empty)
            throw new ArgumentException("KSSCP requires a bounded registry name, SQL connection and tenant.");
        Name = name;
        _connectionString = connectionString;
        _tenantId = tenantId;
        _events = events ?? throw new ArgumentNullException(nameof(events));
        _eventType = eventType ?? $"KRPT.REGISTRY.{name.ToUpperInvariant()}_CHANGED";
    }

    private T? Decode(string id, string payload, long version)
    {
        if (version <= 0)
            throw new InvalidOperationException("KSSCP registry contains an invalid version.");
        var record = JsonSerializer.Deserialize<T>(payload, KsscpJson.Options);
        if (record is null)
            throw new InvalidOperationException("KSSCP registry contains a null payload.");
        if (record is object instance && !typeof(T).IsValueType)
            _versions.Add(instance, new ReadVersion(id, version));
        return record;
    }

    public async Task VerifyReadyAsync(string expectedDatabase, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(expectedDatabase) || expectedDatabase.Length > 128)
            throw new ArgumentException("KSSCP readiness requires the expected database.", nameof(expectedDatabase));
        await using var conn = KoreDb.Create(_connectionString, KoreDb.SqlServer);
        await conn.OpenAsync(ct);
        await using var database = conn.Command("SELECT DB_NAME()");
        if (!string.Equals((string?)await database.ExecuteScalarAsync(ct), expectedDatabase, StringComparison.Ordinal))
            throw new InvalidOperationException("KSSCP connection targets a different database.");
        await using var schema = conn.Command("""
            SELECT COUNT(*) FROM (VALUES
                ('Registry','tenant_id','uniqueidentifier',16),
                ('Registry','registry','varchar',128),
                ('Registry','id','nvarchar',512),
                ('Registry','payload','nvarchar',-1),
                ('Registry','version','bigint',8),
                ('RegistryHistory','tenant_id','uniqueidentifier',16),
                ('RegistryHistory','registry','varchar',128),
                ('RegistryHistory','id','nvarchar',512),
                ('RegistryHistory','version','bigint',8),
                ('RegistryHistory','operation_id','varchar',128),
                ('RegistryHistory','correlation_id','nvarchar',512),
                ('RegistryHistory','payload_hash','char',64),
                ('RegistryHistory','payload','nvarchar',-1),
                ('RegistryHistory','recorded_at','datetimeoffset',10)
            ) AS required(table_name,column_name,type_name,max_length)
            JOIN sys.tables AS tables ON tables.name=required.table_name AND tables.schema_id=SCHEMA_ID(N'ksscp')
            JOIN sys.columns AS columns ON columns.object_id=tables.object_id AND columns.name=required.column_name
            JOIN sys.types AS types ON types.user_type_id=columns.user_type_id AND types.name=required.type_name
                        WHERE columns.max_length=required.max_length AND columns.is_nullable=0 AND columns.is_computed=0
                            AND (required.column_name<>'recorded_at' OR columns.scale=7)
              AND (required.column_name NOT IN ('registry','id','operation_id')
                   OR columns.collation_name='Latin1_General_100_BIN2');
            SELECT tables.name,indexes.is_primary_key,
                STRING_AGG(CONVERT(nvarchar(max),columns.name),',') WITHIN GROUP (ORDER BY keys.key_ordinal)
            FROM sys.tables AS tables
            JOIN sys.indexes AS indexes ON indexes.object_id=tables.object_id
            JOIN sys.index_columns AS keys ON keys.object_id=indexes.object_id AND keys.index_id=indexes.index_id
            JOIN sys.columns AS columns ON columns.object_id=keys.object_id AND columns.column_id=keys.column_id
            WHERE tables.schema_id=SCHEMA_ID(N'ksscp') AND tables.name IN ('Registry','RegistryHistory')
              AND indexes.is_unique=1 AND indexes.is_disabled=0 AND indexes.has_filter=0 AND keys.key_ordinal>0
            GROUP BY tables.name,indexes.index_id,indexes.is_primary_key;
            """);
        await using var reader = await schema.ExecuteReaderAsync(ct);
        if (!await reader.ReadAsync(ct) || reader.GetInt32(0) != 14)
            throw new InvalidOperationException("KSSCP SQL schema is missing or incompatible; apply the existing migration through the authorized deployment path.");
        var registryKey = false;
        var historyKey = false;
        var operationKey = false;
        await reader.NextResultAsync(ct);
        while (await reader.ReadAsync(ct))
        {
            var table = reader.GetString(0);
            var primary = reader.GetBoolean(1);
            var keys = reader.GetString(2);
            registryKey |= table == "Registry" && primary && keys == "tenant_id,registry,id";
            historyKey |= table == "RegistryHistory" && primary && keys == "tenant_id,registry,id,version";
            operationKey |= table == "RegistryHistory" && keys == "tenant_id,registry,operation_id";
        }
        if (!registryKey || !historyKey || !operationKey)
            throw new InvalidOperationException("KSSCP SQL schema is missing required tenant-scoped uniqueness constraints.");
    }

    private async Task ValidateHistoryAsync(DbConnection conn, DbTransaction tx, string id, CancellationToken ct)
    {
        await using var current = conn.Command("SELECT payload,version FROM ksscp.Registry WITH (UPDLOCK,HOLDLOCK) WHERE tenant_id=@t AND registry=@r AND id=@i", tx);
        current.AddParam("t", _tenantId); current.AddParam("r", Name); current.AddParam("i", id);
        string? currentPayload = null;
        long currentVersion = 0;
        await using (var reader = await current.ExecuteReaderAsync(ct))
        {
            if (await reader.ReadAsync(ct))
            {
                currentPayload = reader.GetString(0);
                currentVersion = reader.GetInt64(1);
                if (currentVersion <= 0)
                    throw new InvalidOperationException("KSSCP registry contains an invalid version.");
            }
        }
        await using var history = conn.Command("SELECT version,payload_hash,payload FROM ksscp.RegistryHistory WITH (UPDLOCK,HOLDLOCK) WHERE tenant_id=@t AND registry=@r AND id=@i ORDER BY version", tx);
        history.AddParam("t", _tenantId); history.AddParam("r", Name); history.AddParam("i", id);
        long version = 0;
        string? lastPayload = null;
        await using var entries = await history.ExecuteReaderAsync(ct);
        while (await entries.ReadAsync(ct))
        {
            lastPayload = entries.GetString(2);
            var hash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(lastPayload)));
            if (entries.GetInt64(0) != checked(++version) || entries.GetString(1) != hash)
                throw new InvalidOperationException("KSSCP registry history is discontinuous or its payload hash is invalid.");
            Decode(id, lastPayload, version);
        }
        if (version != currentVersion || lastPayload != currentPayload)
            throw new InvalidOperationException("KSSCP registry head does not match its history.");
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
        return await reader.ReadAsync(ct) ? Decode(id, reader.GetString(0), reader.GetInt64(1)) : default;
    }

    public async Task<IReadOnlyList<T>> ListAsync(CancellationToken ct = default)
    {
        await using var conn = KoreDb.Create(_connectionString, KoreDb.SqlServer);
        await conn.OpenAsync(ct);
        await using var cmd = conn.Command("SELECT id,payload,version FROM ksscp.Registry WHERE tenant_id=@t AND registry=@r ORDER BY id");
        cmd.AddParam("t", _tenantId);
        cmd.AddParam("r", Name);
        var results = new List<T>();
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        while (await reader.ReadAsync(ct))
        {
            var item = Decode(reader.GetString(0), reader.GetString(1), reader.GetInt64(2));
            if (item is not null) results.Add(item);
        }
        return results;
    }

    public Task PutAsync(string id, T record, string correlationId, CancellationToken ct = default)
    {
        var expected = record is object instance && _versions.TryGetValue(instance, out var read)
            ? read.Version : 0;
        if (record is object selected && _versions.TryGetValue(selected, out var observed) && observed.Id != id)
            throw new ArgumentException("KSSCP read version belongs to a different record.");
        var operation = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(
            JsonSerializer.Serialize(new { id, expected, correlationId }))));
        return PutVersionedAsync(id, record, expected, operation, correlationId, ct);
    }

    public Task ReplaceAsync(string id, T original, T updated, string correlationId, CancellationToken ct = default)
    {
        if (typeof(T).IsValueType || original is not object instance || !_versions.TryGetValue(instance, out var read))
            throw new ArgumentException("KSSCP replacement requires an original read by this registry.", nameof(original));
        if (read.Id != id ||
            (updated is object selected && _versions.TryGetValue(selected, out var observed) && observed.Id != id))
            throw new ArgumentException("KSSCP read version belongs to a different record.", nameof(id));
        var expected = read.Version;
        var operation = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(
            JsonSerializer.Serialize(new { id, expected, correlationId }))));
        return PutVersionedAsync(id, updated, expected, operation, correlationId, ct);
    }

    public async Task PutVersionedAsync(string id, T record, long expectedVersion,
        string operationId, string correlationId, CancellationToken ct = default)
    {
        if (record is null || string.IsNullOrWhiteSpace(id) || id.Length > 256 || expectedVersion < 0 || expectedVersion == long.MaxValue ||
            string.IsNullOrWhiteSpace(operationId) || operationId.Length > 128 || operationId.Any(character => character > 127) ||
            string.IsNullOrWhiteSpace(correlationId) || correlationId.Length > 256)
            throw new ArgumentException("KSSCP write requires identity, version, operation and correlation.");
        var payload = JsonSerializer.Serialize(record, KsscpJson.Options);
        var hash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(payload)));
        var committed = false;
        try
        {
            await using var conn = KoreDb.Create(_connectionString, KoreDb.SqlServer);
            await conn.OpenAsync(ct);
            await using var tx = await conn.BeginTransactionAsync(IsolationLevel.Serializable, ct);
            await ValidateHistoryAsync(conn, tx, id, ct);
            await using var prior = conn.Command("SELECT id,payload_hash,payload,version FROM ksscp.RegistryHistory WITH (UPDLOCK,HOLDLOCK) WHERE tenant_id=@t AND registry=@r AND operation_id=@o", tx);
            prior.AddParam("t", _tenantId); prior.AddParam("r", Name); prior.AddParam("o", operationId);
            var duplicate = false;
            await using (var reader = await prior.ExecuteReaderAsync(ct))
            {
                if (await reader.ReadAsync(ct))
                {
                    if (reader.GetString(0) != id || reader.GetString(1) != hash || reader.GetString(2) != payload ||
                        reader.GetInt64(3) != expectedVersion + 1)
                        throw new InvalidOperationException("KSSCP operation ID reused with different content or version.");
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
            committed = true;
            if (record is object updated && !typeof(T).IsValueType)
            {
                _versions.Remove(updated);
                _versions.Add(updated, new ReadVersion(id, expectedVersion + 1));
            }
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
        catch (Exception writeError)
        {
            try
            {
                await _events.EmitAsync(new KsscpEvent
                {
                    EventType = committed ? "KRPT.REGISTRY.SQL_EVENT_FAILED" : "KRPT.REGISTRY.SQL_WRITE_FAILED", CorrelationId = correlationId,
                    TimestampUtc = DateTimeOffset.UtcNow,
                    Attributes = new Dictionary<string, string>
                    {
                        ["registry"] = Name, ["tenantId"] = _tenantId.ToString(),
                        ["recordId"] = id, ["operationId"] = operationId, ["committed"] = committed.ToString()
                    }
                }, CancellationToken.None);
            }
            catch (Exception eventError)
            {
                throw new AggregateException("KSSCP write failed and its failure event could not be emitted.", writeError, eventError);
            }
            throw;
        }
    }
}