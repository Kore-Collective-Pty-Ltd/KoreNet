using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Finality;
using KoreNet.Ksscp.Persistence;
using KoreNet.Ksscp.Registry;
using Microsoft.Data.SqlClient;
using Xunit;

namespace KoreNet.Ksscp.Tests;

public sealed class LocalSqlFactAttribute : FactAttribute
{
    public LocalSqlFactAttribute()
    {
        if (string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable(DisposableKsscpSql.ConnectionVariable)) ||
            Environment.GetEnvironmentVariable(DisposableKsscpSql.OptInVariable) != "true")
            Skip = "Requires explicit disposable LOCAL SQL Server configuration; no production or LocalDB endpoint is permitted.";
    }
}

[Trait("Category", "LocalSqlIntegration")]
public sealed class MssqlRegistryIntegrationTests
{
    private static TenantRecord Record(string institution = "institution") =>
        new() { TenantId = "tenant", InstitutionId = institution };

    private static MssqlKsscpRegistry<TenantRecord> Registry(DisposableKsscpSql database, Guid tenant,
        IKsscpEventSink? events = null, string name = "tenant") =>
        new(name, database.ConnectionString, tenant, events ?? new InMemoryKsscpEventSink());

    [LocalSqlFact]
    public async Task Readiness_rejects_missing_schema_without_creating_it_and_checks_database()
    {
        await using var database = await DisposableKsscpSql.CreateAsync();
        var registry = Registry(database, Guid.NewGuid());
        var missing = await Assert.ThrowsAsync<InvalidOperationException>(() => registry.VerifyReadyAsync(database.Name));
        Assert.Contains("schema", missing.Message);
        Assert.Equal(0L, await database.CountAsync("SELECT COUNT_BIG(*) FROM sys.schemas WHERE name=N'ksscp'"));
        await database.ApplySchemaAsync();
        await registry.VerifyReadyAsync(database.Name);
        await Assert.ThrowsAsync<InvalidOperationException>(() => registry.VerifyReadyAsync("master"));
    }

    [LocalSqlFact]
    public async Task Readiness_rejects_missing_replay_uniqueness_and_wrong_column_shape()
    {
        await using var database = await DisposableKsscpSql.CreateAsync();
        await database.ApplySchemaAsync();
        var registry = Registry(database, Guid.NewGuid());
        await using (var connection = new SqlConnection(database.ConnectionString))
        {
            await connection.OpenAsync();
            await using var query = new SqlCommand("SELECT name FROM sys.key_constraints WHERE parent_object_id=OBJECT_ID(N'ksscp.RegistryHistory') AND type='UQ'", connection);
            var constraint = Assert.IsType<string>(await query.ExecuteScalarAsync());
            var quoted = new SqlCommandBuilder().QuoteIdentifier(constraint);
            await database.ExecuteAsync($"ALTER TABLE ksscp.RegistryHistory DROP CONSTRAINT {quoted}");
        }
        await Assert.ThrowsAsync<InvalidOperationException>(() => registry.VerifyReadyAsync(database.Name));
        await database.ExecuteAsync("ALTER TABLE ksscp.RegistryHistory ADD UNIQUE(tenant_id,registry,operation_id)");
        await database.ExecuteAsync("ALTER TABLE ksscp.RegistryHistory ALTER COLUMN correlation_id nvarchar(128) NOT NULL");
        await Assert.ThrowsAsync<InvalidOperationException>(() => registry.VerifyReadyAsync(database.Name));
    }

    [LocalSqlFact]
    public async Task Writes_preserve_versioned_history_payload_hashes_and_correlated_events()
    {
        await using var database = await DisposableKsscpSql.CreateReadyAsync();
        var events = new InMemoryKsscpEventSink();
        var registry = Registry(database, Guid.NewGuid(), events);
        await registry.PutVersionedAsync("id", Record(), 0, "create", "correlation-create");
        await registry.PutVersionedAsync("id", Record("updated"), 1, "update", "correlation-update");
        Assert.Equal(Record("updated"), await registry.GetAsync("id"));
        Assert.Equal(Record("updated"), Assert.Single(await registry.ListAsync()));
        await using var connection = new SqlConnection(database.ConnectionString);
        await connection.OpenAsync();
        await using var command = new SqlCommand("SELECT version,operation_id,correlation_id,payload_hash,payload FROM ksscp.RegistryHistory ORDER BY version", connection);
        await using var reader = await command.ExecuteReaderAsync();
        Assert.True(await reader.ReadAsync());
        Assert.Equal(1, reader.GetInt64(0));
        Assert.Equal("create", reader.GetString(1));
        Assert.Equal("correlation-create", reader.GetString(2));
        Assert.Equal(Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(reader.GetString(4)))), reader.GetString(3));
        Assert.Equal(Record(), JsonSerializer.Deserialize<TenantRecord>(reader.GetString(4), KsscpJson.Options));
        Assert.True(await reader.ReadAsync());
        Assert.Equal(2, reader.GetInt64(0));
        Assert.Equal("update", reader.GetString(1));
        Assert.Equal("correlation-update", reader.GetString(2));
        Assert.Equal(Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(reader.GetString(4)))), reader.GetString(3));
        Assert.Equal(Record("updated"), JsonSerializer.Deserialize<TenantRecord>(reader.GetString(4), KsscpJson.Options));
        Assert.False(await reader.ReadAsync());
        Assert.Equal(2, events.Events.Count);
        Assert.All(events.Events, evt =>
        {
            Assert.Equal("KRPT.REGISTRY.TENANT_CHANGED", evt.EventType);
            Assert.Equal("False", evt.Attributes["duplicate"]);
            Assert.Equal("id", evt.Attributes["recordId"]);
            Assert.True(Guid.TryParse(evt.Attributes["tenantId"], out _));
        });
        Assert.Equal("correlation-update", events.Events[1].CorrelationId);
    }

    [LocalSqlFact]
    public async Task Stale_versions_and_concurrent_creates_do_not_append_history()
    {
        await using var database = await DisposableKsscpSql.CreateReadyAsync();
        var tenant = Guid.NewGuid();
        var first = Registry(database, tenant);
        var second = Registry(database, tenant);
        var outcomes = await Task.WhenAll(
            CaptureWriteAsync(first, "first"), CaptureWriteAsync(second, "second"));
        Assert.Single(outcomes, outcome => outcome is null);
        var conflict = Assert.IsType<SqlException>(Assert.Single(outcomes, outcome => outcome is not null));
        Assert.Equal(51001, conflict.Number);
        Assert.Equal(1L, await database.CountAsync("SELECT COUNT_BIG(*) FROM ksscp.RegistryHistory"));
        var stale = await Assert.ThrowsAsync<SqlException>(() => first.PutVersionedAsync("id", Record("stale"), 0, "stale", "correlation"));
        Assert.Equal(51001, stale.Number);
        Assert.Equal(Record(), await first.GetAsync("id"));
        Assert.Equal(1L, await database.CountAsync("SELECT COUNT_BIG(*) FROM ksscp.RegistryHistory"));
    }

    private static async Task<Exception?> CaptureWriteAsync(MssqlKsscpRegistry<TenantRecord> registry, string operation)
    {
        return await Xunit.Record.ExceptionAsync(() => registry.PutVersionedAsync("id", Record(), 0, operation, "correlation"));
    }

    [LocalSqlFact]
    public async Task Replay_survives_new_instance_without_appending_or_overwriting_newer_state()
    {
        await using var database = await DisposableKsscpSql.CreateReadyAsync();
        var tenant = Guid.NewGuid();
        var registry = Registry(database, tenant);
        await registry.PutVersionedAsync("id", Record(), 0, "create", "correlation");
        await registry.PutVersionedAsync("id", Record("newer"), 1, "update", "correlation");
        var events = new InMemoryKsscpEventSink();
        var restarted = Registry(database, tenant, events);
        var replay = Record();
        await restarted.PutVersionedAsync("id", replay, 0, "create", "correlation");
        Assert.Equal("True", Assert.Single(events.Events).Attributes["duplicate"]);
        Assert.Equal(Record("newer"), await restarted.GetAsync("id"));
        var stale = await Assert.ThrowsAsync<SqlException>(() => restarted.PutAsync("id", replay, "new-correlation"));
        Assert.Equal(51001, stale.Number);
        Assert.Equal(2L, await database.CountAsync("SELECT COUNT_BIG(*) FROM ksscp.RegistryHistory"));
    }

    [LocalSqlFact]
    public async Task Operation_reuse_rejects_different_payload_identity_and_expected_version()
    {
        await using var database = await DisposableKsscpSql.CreateReadyAsync();
        var registry = Registry(database, Guid.NewGuid());
        await registry.PutVersionedAsync("id", Record(), 0, "create", "correlation");
        await Assert.ThrowsAsync<InvalidOperationException>(() => registry.PutVersionedAsync("id", Record("changed"), 0, "create", "correlation"));
        await Assert.ThrowsAsync<InvalidOperationException>(() => registry.PutVersionedAsync("other-id", Record(), 0, "create", "correlation"));
        await Assert.ThrowsAsync<InvalidOperationException>(() => registry.PutVersionedAsync("id", Record(), 1, "create", "correlation"));
        Assert.Equal(1L, await database.CountAsync("SELECT COUNT_BIG(*) FROM ksscp.RegistryHistory"));
        Assert.Null(await registry.GetAsync("other-id"));
    }

    [LocalSqlFact]
    public async Task Tenant_and_registry_boundaries_isolate_reads_writes_and_operation_ids()
    {
        await using var database = await DisposableKsscpSql.CreateReadyAsync();
        var firstTenant = Guid.NewGuid();
        var first = Registry(database, firstTenant);
        var second = Registry(database, Guid.NewGuid());
        var otherRegistry = Registry(database, firstTenant, name: "other");
        await first.PutVersionedAsync("id", Record("first"), 0, "shared-operation", "correlation");
        Assert.Null(await second.GetAsync("id"));
        Assert.Empty(await second.ListAsync());
        Assert.Null(await otherRegistry.GetAsync("id"));
        await second.PutVersionedAsync("id", Record("second"), 0, "shared-operation", "correlation");
        await otherRegistry.PutVersionedAsync("id", Record("other"), 0, "shared-operation", "correlation");
        Assert.Equal(Record("first"), Assert.Single(await first.ListAsync()));
        Assert.Equal(Record("second"), Assert.Single(await second.ListAsync()));
        Assert.Equal(Record("other"), Assert.Single(await otherRegistry.ListAsync()));
        Assert.Equal(3L, await database.CountAsync("SELECT COUNT_BIG(*) FROM ksscp.RegistryHistory"));
    }

    [LocalSqlFact]
    public async Task Read_versions_are_tracked_by_identity_for_get_list_and_successful_put()
    {
        await using var database = await DisposableKsscpSql.CreateReadyAsync();
        var registry = Registry(database, Guid.NewGuid());
        var record = Record();
        await registry.PutAsync("id", record, "correlation");
        await registry.PutAsync("id", record, "correlation");
        var fetched = Assert.IsType<TenantRecord>(await registry.GetAsync("id"));
        await Assert.ThrowsAsync<ArgumentException>(() => registry.PutAsync("wrong-id", fetched, "correlation"));
        await registry.PutAsync("id", fetched, "correlation");
        var listed = Assert.Single(await registry.ListAsync());
        await Assert.ThrowsAsync<ArgumentException>(() => registry.PutAsync("wrong-id", listed, "correlation"));
        await registry.PutAsync("id", listed, "correlation");
        Assert.Equal(4L, await database.CountAsync("SELECT MAX(version) FROM ksscp.RegistryHistory"));
    }

    [LocalSqlFact]
    public async Task Corrupt_history_blocks_both_replay_and_update_without_partial_writes()
    {
        foreach (var corruption in new[]
        {
            "DELETE FROM ksscp.RegistryHistory WHERE version=1",
            "UPDATE ksscp.RegistryHistory SET payload_hash=REPLICATE('0',64) WHERE version=1",
            "UPDATE ksscp.Registry SET payload=N'{}'",
            "DELETE FROM ksscp.Registry"
        })
        {
            await using var database = await DisposableKsscpSql.CreateReadyAsync();
            var registry = Registry(database, Guid.NewGuid());
            await registry.PutVersionedAsync("id", Record(), 0, "create", "correlation");
            await registry.PutVersionedAsync("id", Record("updated"), 1, "update", "correlation");
            await database.ExecuteAsync(corruption);
            var before = await database.CountAsync("SELECT COUNT_BIG(*) FROM ksscp.RegistryHistory");
            await Assert.ThrowsAsync<InvalidOperationException>(() => registry.PutVersionedAsync("id", Record(), 0, "create", "correlation"));
            await Assert.ThrowsAsync<InvalidOperationException>(() => registry.PutVersionedAsync("id", Record("next"), 2, "next", "correlation"));
            Assert.Equal(before, await database.CountAsync("SELECT COUNT_BIG(*) FROM ksscp.RegistryHistory"));
        }
    }

    [LocalSqlFact]
    public async Task Incompatible_json_is_not_silently_omitted_from_reads()
    {
        await using var database = await DisposableKsscpSql.CreateReadyAsync();
        var registry = Registry(database, Guid.NewGuid());
        await registry.PutVersionedAsync("id", Record(), 0, "create", "correlation");
        await database.ExecuteAsync("UPDATE ksscp.Registry SET payload=N'[]'");
        await Assert.ThrowsAsync<JsonException>(() => registry.GetAsync("id"));
        await Assert.ThrowsAsync<JsonException>(() => registry.ListAsync());
    }

    [LocalSqlFact]
    public async Task Post_commit_event_failure_is_distinct_and_replay_remains_idempotent()
    {
        await using var database = await DisposableKsscpSql.CreateReadyAsync();
        var sink = new FailOnceEventSink();
        var registry = Registry(database, Guid.NewGuid(), sink);
        var record = Record();
        await Assert.ThrowsAsync<InvalidOperationException>(() => registry.PutVersionedAsync("id", record, 0, "create", "correlation"));
        Assert.Equal(Record(), await registry.GetAsync("id"));
        var failure = Assert.Single(sink.Events.Events);
        Assert.Equal("KRPT.REGISTRY.SQL_EVENT_FAILED", failure.EventType);
        Assert.Equal("True", failure.Attributes["committed"]);
        await registry.PutVersionedAsync("id", record, 0, "create", "correlation");
        Assert.Equal("True", sink.Events.Events[1].Attributes["duplicate"]);
        await registry.PutAsync("id", record, "next-correlation");
        Assert.Equal(2L, await database.CountAsync("SELECT COUNT_BIG(*) FROM ksscp.RegistryHistory"));
    }

    [LocalSqlFact]
    public async Task Finality_graph_survives_restart_and_rejects_evidence_reassignment()
    {
        await using var database = await DisposableKsscpSql.CreateReadyAsync();
        var tenant = Guid.NewGuid();
        var factory = new MssqlKsscpRegistryFactory(database.ConnectionString, tenant);
        var first = new MssqlFinalityEvidenceGraph(factory, new InMemoryKsscpEventSink());
        var item = KsscpFixture.Evidence("KORE-TEST", TruthDimension.RailTransport, EvidenceClass.H)
            with { EvidenceId = "offline-evidence-1" };
        var stored = await first.AppendAsync(item, "offline-correlation-1");
        var restarted = new MssqlFinalityEvidenceGraph(factory, new InMemoryKsscpEventSink());
        Assert.Equal(stored.EvidenceHash, Assert.Single(await restarted.GetChainAsync(item.KoreId)).EvidenceHash);
        Assert.True(await restarted.VerifyChainAsync(item.KoreId));
        Assert.Equal(stored.EvidenceHash, (await restarted.AppendAsync(item, "offline-replay")).EvidenceHash);
        Assert.Single(await restarted.GetChainAsync(item.KoreId));
        await Assert.ThrowsAsync<InvalidOperationException>(() => restarted.AppendAsync(
            item with { Amount = "2" }, "offline-conflict"));
        await Assert.ThrowsAsync<InvalidOperationException>(() => restarted.AppendAsync(
            item with { AuthorityClass = EvidenceClass.B }, "offline-unverified"));
        await restarted.AppendAsync(item with { EvidenceId = "offline-evidence-2" }, "offline-correlation-2");
        Assert.Equal(2, (await first.GetChainAsync(item.KoreId)).Count);
        Assert.True(await first.VerifyChainAsync(item.KoreId));
    }

    [LocalSqlFact]
    public async Task Canonical_identity_survives_restart_and_preserves_alias_ownership()
    {
        await using var database = await DisposableKsscpSql.CreateReadyAsync();
        var factory = new MssqlKsscpRegistryFactory(database.ConnectionString, Guid.NewGuid());
        var first = new MssqlCanonicalTransactionIdentityService(factory, new InMemoryKsscpEventSink());
        var a = new CanonicalTransactionIdentity { KoreId = "KORE-A", Uetr = Guid.NewGuid().ToString() };
        var b = new CanonicalTransactionIdentity { KoreId = "KORE-B", Uetr = Guid.NewGuid().ToString() };
        await first.RegisterAsync(a, "test-a");
        await first.RegisterAsync(b, "test-b");
        var restarted = new MssqlCanonicalTransactionIdentityService(factory, new InMemoryKsscpEventSink());
        Assert.Equal(a, await restarted.CorrelateAsync(a.Uetr!));
        await Assert.ThrowsAsync<InvalidOperationException>(() => restarted.AmendAsync(
            b.KoreId, x => x with { ExternalReference = a.Uetr }, "test-collision"));
        await Assert.ThrowsAsync<InvalidOperationException>(() => restarted.AmendAsync(
            a.KoreId, x => x with { Uetr = b.Uetr }, "test-reassignment"));
        var amended = await restarted.AmendAsync(a.KoreId,
            x => x with { PostingId = "OFFLINE-POSTING-A" }, "test-amend");
        Assert.Equal(amended, await first.CorrelateAsync("OFFLINE-POSTING-A"));
        Assert.Equal(b, await first.CorrelateAsync(b.Uetr!));
    }

    private sealed class FailOnceEventSink : IKsscpEventSink
    {
        public InMemoryKsscpEventSink Events { get; } = new();
        private bool _failed;
        public ValueTask EmitAsync(KsscpEvent evt, CancellationToken ct = default)
        {
            if (!_failed)
            {
                _failed = true;
                return ValueTask.FromException(new InvalidOperationException("Test-only event failure"));
            }
            return Events.EmitAsync(evt, ct);
        }
    }
}

internal sealed class DisposableKsscpSql : IAsyncDisposable
{
    internal const string ConnectionVariable = "KSSCP_TEST_LOCAL_SQL_CONNECTION_STRING";
    internal const string OptInVariable = "KSSCP_TEST_LOCAL_SQL_DISPOSABLE";
    private readonly string _masterConnection;
    public string Name { get; } = $"KsscpRegistryTest_{Guid.NewGuid():N}";
    public string ConnectionString { get; }
    private bool _created;

    private DisposableKsscpSql(SqlConnectionStringBuilder builder)
    {
        _masterConnection = builder.ConnectionString;
        builder.InitialCatalog = Name;
        ConnectionString = builder.ConnectionString;
    }

    internal static SqlConnectionStringBuilder ValidateConfiguration(string connectionString, string? optIn)
    {
        if (optIn != "true")
            throw new InvalidOperationException("Disposable local SQL tests require explicit opt-in.");
        var builder = new SqlConnectionStringBuilder(connectionString);
        var endpoint = builder.DataSource.Split(',');
        if (endpoint.Length != 2 ||
            endpoint[0].ToLowerInvariant() is not ("tcp:localhost" or "tcp:127.0.0.1" or "tcp:[::1]") ||
            !int.TryParse(endpoint[1], NumberStyles.None, CultureInfo.InvariantCulture, out var port) || port is < 1 or > 65535 ||
            !string.IsNullOrEmpty(builder.AttachDBFilename) || builder.UserInstance ||
            !string.IsNullOrEmpty(builder.FailoverPartner) ||
            (!string.IsNullOrEmpty(builder.InitialCatalog) && builder.InitialCatalog != "master"))
            throw new InvalidOperationException("Only an explicit loopback TCP port on a disposable local SQL Server, with no existing application database, is permitted.");
        builder.InitialCatalog = "master";
        builder.Pooling = false;
        builder.ConnectTimeout = 5;
        builder.ConnectRetryCount = 0;
        return builder;
    }

    public static async Task<DisposableKsscpSql> CreateAsync()
    {
        var supplied = Environment.GetEnvironmentVariable(ConnectionVariable);
        if (string.IsNullOrWhiteSpace(supplied))
            throw new InvalidOperationException("Disposable local SQL connection is not configured.");
        var database = new DisposableKsscpSql(ValidateConfiguration(supplied, Environment.GetEnvironmentVariable(OptInVariable)));
        await using var connection = new SqlConnection(database._masterConnection);
        await connection.OpenAsync();
        await using var create = new SqlCommand($"CREATE DATABASE [{database.Name}]", connection);
        await create.ExecuteNonQueryAsync();
        database._created = true;
        return database;
    }

    public static async Task<DisposableKsscpSql> CreateReadyAsync()
    {
        var database = await CreateAsync();
        try
        {
            await database.ApplySchemaAsync();
            return database;
        }
        catch (Exception schemaError)
        {
            try { await database.DisposeAsync(); }
            catch (Exception cleanupError) { throw new AggregateException(schemaError, cleanupError); }
            throw;
        }
    }

    public async Task ApplySchemaAsync()
    {
        for (var directory = new DirectoryInfo(AppContext.BaseDirectory); directory is not null; directory = directory.Parent)
        {
            var path = Path.Combine(directory.FullName, "src", "KoreNet.Ksscp", "Persistence", "Migrations", "20261012_registry_sql_v1.sql");
            if (File.Exists(path))
            {
                await ExecuteAsync(await File.ReadAllTextAsync(path));
                return;
            }
        }
        throw new FileNotFoundException("Existing KSSCP migration must be available in the repository checkout.");
    }

    public async Task ExecuteAsync(string sql)
    {
        await using var connection = new SqlConnection(ConnectionString);
        await connection.OpenAsync();
        await using var command = new SqlCommand(sql, connection);
        await command.ExecuteNonQueryAsync();
    }

    public async Task<long> CountAsync(string sql)
    {
        await using var connection = new SqlConnection(ConnectionString);
        await connection.OpenAsync();
        await using var command = new SqlCommand(sql, connection);
        return Convert.ToInt64(await command.ExecuteScalarAsync(), CultureInfo.InvariantCulture);
    }

    public async ValueTask DisposeAsync()
    {
        if (!_created) return;
        await using var connection = new SqlConnection(_masterConnection);
        await connection.OpenAsync();
        await using var drop = new SqlCommand($"ALTER DATABASE [{Name}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE; DROP DATABASE [{Name}]", connection);
        await drop.ExecuteNonQueryAsync();
        _created = false;
    }
}
