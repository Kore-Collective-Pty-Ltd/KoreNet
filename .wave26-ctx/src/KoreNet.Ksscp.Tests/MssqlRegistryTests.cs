using Microsoft.Data.SqlClient;
using System.Text.Json;
using KoreNet.Ksscp.Delegation;
using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Persistence;
using KoreNet.Ksscp.Registry;
using Xunit;

namespace KoreNet.Ksscp.Tests;

public class MssqlRegistryTests
{
    private static Dictionary<string, string?> StorageSettings(string? provider = null) => new()
    {
        ["KSSCP_REGISTRY_STORE"] = provider,
        ["KSSCP_SQL_WRITER_CONNECTION_STRING"] = "offline-only",
        ["KSSCP_SQL_TENANT_ID"] = "11111111-1111-4111-8111-111111111111"
    };

    [Theory]
    [InlineData(null)]
    [InlineData("sql")]
    [InlineData("mssql")]
    [InlineData("sqlserver")]
    [InlineData("azuresql")]
    public void Storage_selection_defaults_to_sql_and_accepts_explicit_sql_aliases(string? provider)
    {
        var settings = StorageSettings(provider);
        Assert.IsType<MssqlKsscpRegistryFactory>(KsscpRegistryStoreConfiguration.Create(name => settings.GetValueOrDefault(name)));
    }

    [Theory]
    [InlineData("")]
    [InlineData("unknown")]
    [InlineData("memory")]
    public void Production_storage_cannot_fall_back_to_memory(string provider)
    {
        var settings = StorageSettings(provider);
        Assert.Throws<InvalidOperationException>(() => KsscpRegistryStoreConfiguration.Create(name => settings.GetValueOrDefault(name)));
    }

    [Fact]
    public void Memory_storage_requires_both_explicit_provider_and_development_context()
    {
        var settings = StorageSettings("memory");
        Assert.IsType<InMemoryKsscpRegistryFactory>(KsscpRegistryStoreConfiguration.Create(name => settings.GetValueOrDefault(name), development: true));
        settings["KSSCP_REGISTRY_STORE"] = null;
        Assert.IsType<MssqlKsscpRegistryFactory>(KsscpRegistryStoreConfiguration.Create(name => settings.GetValueOrDefault(name), development: true));
    }

    [Theory]
    [InlineData("KSSCP_SQL_WRITER_CONNECTION_STRING", null)]
    [InlineData("KSSCP_SQL_TENANT_ID", null)]
    [InlineData("KSSCP_SQL_TENANT_ID", "invalid")]
    [InlineData("KSSCP_SQL_TENANT_ID", "00000000-0000-0000-0000-000000000000")]
    public void Sql_storage_requires_writer_and_valid_tenant(string settingName, string? value)
    {
        var settings = StorageSettings();
        settings[settingName] = value;
        Assert.Throws<InvalidOperationException>(() => KsscpRegistryStoreConfiguration.Create(name => settings.GetValueOrDefault(name)));
    }

    [Theory]
    [InlineData("jsonfile")]
    [InlineData("postgres")]
    [InlineData("cosmos")]
    public void Explicit_alternate_storage_requires_its_own_complete_configuration(string provider)
    {
        var settings = StorageSettings(provider);
        Assert.Throws<InvalidOperationException>(() => KsscpRegistryStoreConfiguration.Create(name => settings.GetValueOrDefault(name)));
    }

    [Fact]
    public void Sql_factory_fails_closed_without_configuration()
    {
        Assert.Throws<ArgumentException>(() => new MssqlKsscpRegistryFactory("", Guid.NewGuid()));
        Assert.Throws<ArgumentException>(() => new MssqlKsscpRegistryFactory("offline-only", Guid.Empty));
    }

    [Fact]
    public void Sql_factory_selects_explicit_sql_registry()
    {
        var factory = new MssqlKsscpRegistryFactory("offline-only", Guid.NewGuid());
        Assert.IsType<MssqlKsscpRegistry<TenantRecord>>(factory.Create<TenantRecord>("tenant", new InMemoryKsscpEventSink()));
    }

    [Fact]
    public async Task Invalid_sql_write_never_opens_connection()
    {
        var registry = new MssqlKsscpRegistry<TenantRecord>("tenant", "offline-only", Guid.NewGuid(), new InMemoryKsscpEventSink());
        await Assert.ThrowsAsync<ArgumentException>(() => registry.PutVersionedAsync("original", new TenantRecord
        {
            TenantId = "original-tenant", InstitutionId = "original-institution"
        }, -1, "operation", "correlation"));
    }

    [Theory]
    [InlineData("", 0, "operation", "correlation")]
    [InlineData(" ", 0, "operation", "correlation")]
    [InlineData("original", long.MaxValue, "operation", "correlation")]
    [InlineData("original", 0, "", "correlation")]
    [InlineData("original", 0, "operation", "")]
    [InlineData("original", 0, "\u0100", "correlation")]
    public async Task Invalid_identity_and_version_are_rejected_before_sql(
        string id, long version, string operation, string correlation)
    {
        var registry = new MssqlKsscpRegistry<TenantRecord>("tenant", "offline-only", Guid.NewGuid(), new InMemoryKsscpEventSink());
        await Assert.ThrowsAsync<ArgumentException>(() => registry.PutVersionedAsync(id,
            new TenantRecord { TenantId = "tenant", InstitutionId = "institution" }, version, operation, correlation));
    }

    [Fact]
    public async Task Null_payload_and_overlong_fields_are_rejected_before_sql()
    {
        var registry = new MssqlKsscpRegistry<TenantRecord>("tenant", "offline-only", Guid.NewGuid(), new InMemoryKsscpEventSink());
        var record = new TenantRecord { TenantId = "tenant", InstitutionId = "institution" };
        await Assert.ThrowsAsync<ArgumentException>(() => registry.PutVersionedAsync("id", null!, 0, "operation", "correlation"));
        await Assert.ThrowsAsync<ArgumentException>(() => registry.PutVersionedAsync(new string('i', 257), record, 0, "operation", "correlation"));
        await Assert.ThrowsAsync<ArgumentException>(() => registry.PutVersionedAsync("id", record, 0, new string('o', 129), "correlation"));
        await Assert.ThrowsAsync<ArgumentException>(() => registry.PutVersionedAsync("id", record, 0, "operation", new string('c', 257)));
    }

    [Fact]
    public void Sql_registry_requires_event_sink_and_lossless_registry_name()
    {
        Assert.Throws<ArgumentNullException>(() => new MssqlKsscpRegistry<TenantRecord>("tenant", "offline-only", Guid.NewGuid(), null!));
        Assert.Throws<ArgumentException>(() => new MssqlKsscpRegistry<TenantRecord>("\u0100", "offline-only", Guid.NewGuid(), new InMemoryKsscpEventSink()));
    }

    [Fact]
    public async Task Readiness_requires_explicit_expected_database_before_sql()
    {
        var registry = new MssqlKsscpRegistry<TenantRecord>("tenant", "offline-only", Guid.NewGuid(), new InMemoryKsscpEventSink());
        await Assert.ThrowsAsync<ArgumentException>(() => registry.VerifyReadyAsync(""));
        await Assert.ThrowsAsync<ArgumentException>(() => registry.VerifyReadyAsync(new string('d', 129)));
    }

    [Fact]
    public async Task Sql_failure_emits_correlated_error_without_payload()
    {
        var events = new InMemoryKsscpEventSink();
        var registry = new MssqlKsscpRegistry<TenantRecord>("tenant", "offline-only", Guid.NewGuid(), events);
        await Assert.ThrowsAsync<ArgumentException>(() => registry.PutVersionedAsync("id",
            new TenantRecord { TenantId = "tenant", InstitutionId = "institution" }, 0, "operation", "correlation"));
        var failure = Assert.Single(events.Events);
        Assert.Equal("KRPT.REGISTRY.SQL_WRITE_FAILED", failure.EventType);
        Assert.Equal("correlation", failure.CorrelationId);
        Assert.Equal("operation", failure.Attributes["operationId"]);
        Assert.False(failure.Attributes.ContainsKey("payload"));
    }

    [Fact]
    public async Task Failure_event_error_does_not_hide_original_sql_error()
    {
        var sinkError = new InvalidOperationException("Test-only event failure");
        var registry = new MssqlKsscpRegistry<TenantRecord>("tenant", "offline-only", Guid.NewGuid(), new FailingEventSink(sinkError));
        var failure = await Assert.ThrowsAsync<AggregateException>(() => registry.PutVersionedAsync("id",
            new TenantRecord { TenantId = "tenant", InstitutionId = "institution" }, 0, "operation", "correlation"));
        Assert.IsType<ArgumentException>(failure.InnerExceptions[0]);
        Assert.Same(sinkError, failure.InnerExceptions[1]);
    }

    [Theory]
    [InlineData("tcp:localhost,1433")]
    [InlineData("tcp:127.0.0.1,14330")]
    [InlineData("tcp:[::1],1433")]
    public void Local_sql_fixture_accepts_only_explicit_loopback_port(string endpoint)
    {
        var configuration = DisposableKsscpSql.ValidateConfiguration($"Server={endpoint};Integrated Security=true", "true");
        Assert.Equal("master", configuration.InitialCatalog);
        Assert.False(configuration.Pooling);
        Assert.Equal(5, configuration.ConnectTimeout);
        Assert.Equal(0, configuration.ConnectRetryCount);
    }

    [Theory]
    [InlineData("Server=tcp:remote.invalid,1433")]
    [InlineData("Server=(localdb)\\MSSQLLocalDB")]
    [InlineData("Server=localhost")]
    [InlineData("Server=tcp:localhost,0")]
    [InlineData("Server=tcp:localhost,65536")]
    [InlineData("Server=tcp:localhost,1433;Database=existing-application")]
    [InlineData("Server=tcp:localhost,1433;Failover Partner=remote.invalid")]
    [InlineData("Server=tcp:localhost,1433;AttachDBFilename=existing.mdf")]
    [InlineData("Server=tcp:localhost,1433;User Instance=true")]
    public void Local_sql_fixture_rejects_remote_alias_localdb_and_existing_database(string configuration)
    {
        Assert.Throws<InvalidOperationException>(() => DisposableKsscpSql.ValidateConfiguration(configuration, "true"));
    }

    [Theory]
    [InlineData(null)]
    [InlineData("false")]
    [InlineData("TRUE")]
    public void Local_sql_fixture_requires_exact_disposable_opt_in(string? optIn)
    {
        Assert.Throws<InvalidOperationException>(() => DisposableKsscpSql.ValidateConfiguration("Server=tcp:localhost,1433", optIn));
    }

    private sealed class FailingEventSink(Exception failure) : IKsscpEventSink
    {
        public ValueTask EmitAsync(KsscpEvent evt, CancellationToken ct = default) => ValueTask.FromException(failure);
    }

    [AzureSqlFact]
    public async Task Sql_revocation_clone_preserves_version_and_survives_restart()
    {
        await using var database = await LocalRegistryDatabase.CreateAsync();
        var tenant = Guid.NewGuid();
        var registry = database.Registry<CertificateRecord>(tenant, "certificate");
        var record = new CertificateRecord
        {
            Thumbprint = "certificate", Subject = "synthetic-subject", Issuer = "synthetic-issuer",
            NotBefore = DateTimeOffset.UnixEpoch, NotAfter = DateTimeOffset.UnixEpoch.AddYears(100)
        };
        await registry.PutAsync("certificate", record, "create");
        var read = Assert.IsType<CertificateRecord>(await registry.GetAsync("certificate"));
        await registry.ReplaceAsync("certificate", read, read with { Revoked = true }, "revoke");
        Assert.True((await database.Registry<CertificateRecord>(tenant, "certificate").GetAsync("certificate"))!.Revoked);
        Assert.Equal(2L, await database.VersionAsync(tenant, "certificate", "certificate"));
    }

    [AzureSqlFact]
    public async Task Sql_real_delegation_caller_revokes_clone_and_survives_restart()
    {
        await using var database = await LocalRegistryDatabase.CreateAsync();
        var tenant = Guid.NewGuid();
        var events = new InMemoryKsscpEventSink();
        var registries = new KsscpRegistries(events, new MssqlKsscpRegistryFactory(database.ConnectionString, tenant));
        var framework = new MultiPartyTrustedDelegateFramework(registries, events);
        await registries.Mandate.PutAsync("M-1", KsscpFixture.BankMandate("M-1", "BANK-ZA-01", "payments"), "mandate");
        await framework.IssueDelegationAsync(KsscpFixture.BankDelegation(
            "D-1", "M-1", "BANK-ZA-01", "BANKNODE-01", ["payment_receive"], ["payments"]), "issue");
        Assert.True(await framework.IsDelegatedAsync("BANK-ZA-01", "BANKNODE-01", "payment_receive", "payments", DateTimeOffset.UtcNow));

        var revoked = await framework.RevokeDelegationAsync("D-1", "test-operator", "test-reason", "revoke");

        Assert.True(revoked.Revoked);
        var restarted = new KsscpRegistries(events, new MssqlKsscpRegistryFactory(database.ConnectionString, tenant));
        Assert.True((await restarted.Delegation.GetAsync("D-1"))!.Revoked);
        Assert.False(await new MultiPartyTrustedDelegateFramework(restarted, events)
            .IsDelegatedAsync("BANK-ZA-01", "BANKNODE-01", "payment_receive", "payments", DateTimeOffset.UtcNow));
        Assert.Equal(new long[] { 1, 2 }, await database.HistoryVersionsAsync(tenant, "delegation", "D-1"));
        var revocation = Assert.Single(await restarted.Revocation.ListAsync());
        Assert.Equal("D-1", revocation.TargetId);
        Assert.Equal("test-operator", revocation.RevokedBy);
        Assert.Equal("test-reason", revocation.Reason);
        Assert.Contains(events.Events, evt => evt.EventType == KrptEvents.GovernanceDelegationRevoked && evt.CorrelationId == "revoke");
    }

    [Fact]
    public async Task Non_sql_registry_default_replacement_supports_delegation_caller()
    {
        var events = new InMemoryKsscpEventSink();
        var registries = new KsscpRegistries(events);
        await registries.Mandate.PutAsync("M-1", KsscpFixture.BankMandate("M-1", "BANK-ZA-01", "payments"), "mandate");
        var framework = new MultiPartyTrustedDelegateFramework(registries, events);
        await framework.IssueDelegationAsync(KsscpFixture.BankDelegation(
            "D-1", "M-1", "BANK-ZA-01", "BANKNODE-01", ["payment_receive"], ["payments"]), "issue");
        Assert.True((await framework.RevokeDelegationAsync("D-1", "test-operator", "test-reason", "revoke")).Revoked);
        Assert.True((await registries.Delegation.GetAsync("D-1"))!.Revoked);
        Assert.Single(await registries.Revocation.ListAsync());
    }

    [AzureSqlFact]
    public async Task Sql_replacement_rejects_untracked_originals_wrong_keys_and_other_scopes()
    {
        await using var database = await LocalRegistryDatabase.CreateAsync();
        var tenant = Guid.NewGuid();
        var registry = database.Registry<CertificateRecord>(tenant, "certificate");
        await registry.PutAsync("id", Certificate(), "create");
        await registry.PutAsync("other-id", Certificate(), "create-other");
        var original = (await registry.GetAsync("id"))!;
        var updated = original with { Revoked = true };
        await Assert.ThrowsAsync<ArgumentException>(() => registry.ReplaceAsync("id", original with { }, updated, "untracked"));
        await Assert.ThrowsAsync<ArgumentException>(() => registry.ReplaceAsync("wrong-id", original, updated, "wrong-id"));
        await Assert.ThrowsAsync<ArgumentException>(() => registry.ReplaceAsync("id", null!, updated, "null-original"));
        await Assert.ThrowsAsync<ArgumentException>(() => registry.ReplaceAsync("id", original, null!, "null-updated"));
        var otherRecord = (await registry.GetAsync("other-id"))!;
        await Assert.ThrowsAsync<ArgumentException>(() => registry.ReplaceAsync("id", original, otherRecord, "wrong-updated-id"));
        foreach (var otherScope in new[]
        {
            database.Registry<CertificateRecord>(Guid.NewGuid(), "certificate"),
            database.Registry<CertificateRecord>(tenant, "other-registry"),
            database.Registry<CertificateRecord>(tenant, "certificate")
        })
            await Assert.ThrowsAsync<ArgumentException>(() => otherScope.ReplaceAsync("id", original, updated, "wrong-scope"));
        var blindClone = await Assert.ThrowsAsync<SqlException>(() => registry.PutAsync("id", updated, "blind-clone"));
        Assert.Equal(51001, blindClone.Number);
        Assert.Equal(new long[] { 1 }, await database.HistoryVersionsAsync(tenant, "certificate", "id"));
        Assert.False((await registry.GetAsync("id"))!.Revoked);
        Assert.Null(await registry.GetAsync("wrong-id"));
    }

    [AzureSqlFact]
    public async Task Sql_replacement_replay_preserves_original_version_and_rejects_changed_content()
    {
        await using var database = await LocalRegistryDatabase.CreateAsync();
        var tenant = Guid.NewGuid();
        var events = new InMemoryKsscpEventSink();
        var registry = database.Registry<CertificateRecord>(tenant, "certificate", events);
        await registry.PutAsync("id", Certificate(), "create");
        var original = (await registry.GetAsync("id"))!;
        var revoked = original with { Revoked = true };
        await registry.ReplaceAsync("id", original, revoked, "revoke");
        await registry.PutAsync("id", revoked, "next");
        await registry.ReplaceAsync("id", original, original with { Revoked = true }, "revoke");
        Assert.Equal("True", events.Events.Last().Attributes["duplicate"]);
        await Assert.ThrowsAsync<InvalidOperationException>(() => registry.ReplaceAsync("id", original, original with { Revoked = false }, "revoke"));
        var stale = await Assert.ThrowsAsync<SqlException>(() => registry.ReplaceAsync("id", original, revoked, "stale"));
        Assert.Equal(51001, stale.Number);
        Assert.Equal(new long[] { 1, 2, 3 }, await database.HistoryVersionsAsync(tenant, "certificate", "id"));
        Assert.True((await registry.GetAsync("id"))!.Revoked);
        var listed = Assert.Single(await registry.ListAsync());
        await registry.ReplaceAsync("id", listed, listed with { Revoked = false }, "listed-replacement");
        Assert.Equal(4L, await database.VersionAsync(tenant, "certificate", "id"));
        Assert.False((await registry.GetAsync("id"))!.Revoked);
    }

    [AzureSqlFact]
    public async Task Sql_read_and_list_instances_update_monotonically_and_restart_retrieves_latest()
    {
        await using var database = await LocalRegistryDatabase.CreateAsync();
        var tenant = Guid.NewGuid();
        var registry = database.Registry<CertificateRecord>(tenant, "certificate");
        var created = Certificate();
        await registry.PutAsync("id", created, "create");
        created.Revoked = true;
        await registry.PutAsync("id", created, "update-created-instance");
        var read = Assert.IsType<CertificateRecord>(await registry.GetAsync("id"));
        read.Revoked = false;
        await registry.PutAsync("id", read, "update-read-instance");
        var listed = Assert.Single(await registry.ListAsync());
        listed.Revoked = true;
        await registry.PutAsync("id", listed, "update-listed-instance");
        Assert.Equal(4L, await database.VersionAsync(tenant, "certificate", "id"));
        var restarted = database.Registry<CertificateRecord>(tenant, "certificate");
        Assert.True((await restarted.GetAsync("id"))!.Revoked);
        Assert.True(Assert.Single(await restarted.ListAsync()).Revoked);
        Assert.Equal(new long[] { 1, 2, 3, 4 }, await database.HistoryVersionsAsync(tenant, "certificate", "id"));
        await Assert.ThrowsAsync<ArgumentException>(() => registry.PutAsync("other-id", read, "wrong-key"));
    }

    [AzureSqlFact]
    public async Task Sql_operation_retry_is_idempotent_and_conflicting_reuse_is_rejected()
    {
        await using var database = await LocalRegistryDatabase.CreateAsync();
        var tenant = Guid.NewGuid();
        var registry = database.Registry<TenantRecord>(tenant, "tenant");
        var original = Tenant();
        var updated = original with { Active = false };
        await registry.PutVersionedAsync("id", original, 0, "create", "correlation");
        await registry.PutVersionedAsync("id", updated, 1, "update", "correlation");
        await registry.PutVersionedAsync("id", original, 0, "create", "retry-after-update");
        Assert.False((await registry.GetAsync("id"))!.Active);
        Assert.Equal(2L, await database.VersionAsync(tenant, "tenant", "id"));
        Assert.Equal(new long[] { 1, 2 }, await database.HistoryVersionsAsync(tenant, "tenant", "id"));
        await Assert.ThrowsAsync<InvalidOperationException>(() => registry.PutVersionedAsync("id", updated, 0, "create", "content-conflict"));
        await Assert.ThrowsAsync<InvalidOperationException>(() => registry.PutVersionedAsync("id", original, 1, "create", "version-conflict"));
        await Assert.ThrowsAsync<InvalidOperationException>(() => registry.PutVersionedAsync("other", original, 0, "create", "key-conflict"));
        Assert.Null(await registry.GetAsync("other"));
        Assert.Equal(2L, await database.VersionAsync(tenant, "tenant", "id"));
    }

    [AzureSqlFact]
    public async Task Sql_concurrent_stale_clone_replacements_allow_exactly_one_winner()
    {
        await using var database = await LocalRegistryDatabase.CreateAsync();
        var tenant = Guid.NewGuid();
        var first = database.Registry<CertificateRecord>(tenant, "certificate");
        var second = database.Registry<CertificateRecord>(tenant, "certificate");
        await first.PutAsync("id", Certificate(), "create");
        var firstRead = (await first.GetAsync("id"))!;
        var secondRead = (await second.GetAsync("id"))!;
        var start = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        async Task<Exception?> WriteAsync(MssqlKsscpRegistry<CertificateRecord> registry, CertificateRecord record, string correlation)
        {
            await start.Task;
            return await Record.ExceptionAsync(() => registry.ReplaceAsync("id", record, record with { Revoked = true }, correlation));
        }
        var attempts = new[] { WriteAsync(first, firstRead, "first"), WriteAsync(second, secondRead, "second") };
        start.SetResult();
        var results = await Task.WhenAll(attempts);
        Assert.Single(results, result => result is null);
        Assert.Equal(51001, Assert.IsType<SqlException>(Assert.Single(results, result => result is not null)).Number);
        Assert.Equal(2L, await database.VersionAsync(tenant, "certificate", "id"));
        Assert.Equal(new long[] { 1, 2 }, await database.HistoryVersionsAsync(tenant, "certificate", "id"));
        Assert.True((await second.GetAsync("id"))!.Revoked);
        Assert.False(firstRead.Revoked);
        Assert.False(secondRead.Revoked);
    }

    [AzureSqlTheory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Sql_concurrent_creation_enforces_record_and_operation_uniqueness(bool shareOperation)
    {
        await using var database = await LocalRegistryDatabase.CreateAsync();
        var tenant = Guid.NewGuid();
        var first = database.Registry<TenantRecord>(tenant, "tenant");
        var second = database.Registry<TenantRecord>(tenant, "tenant");
        var start = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        async Task<Exception?> WriteAsync(MssqlKsscpRegistry<TenantRecord> registry, string id, string operation)
        {
            await start.Task;
            return await Record.ExceptionAsync(() => registry.PutVersionedAsync(id, Tenant(), 0, operation, "race"));
        }
        var attempts = new[]
        {
            WriteAsync(first, "first", "first-operation"),
            WriteAsync(second, shareOperation ? "second" : "first", shareOperation ? "first-operation" : "second-operation")
        };
        start.SetResult();
        var results = await Task.WhenAll(attempts);
        Assert.Single(results, result => result is null);
        var failure = Assert.Single(results, result => result is not null);
        if (shareOperation)
            Assert.True(failure is InvalidOperationException || failure is SqlException { Number: 1205 });
        else
            Assert.Equal(51001, Assert.IsType<SqlException>(failure).Number);
        var winner = Assert.Single(await first.ListAsync());
        Assert.Equal("tenant", winner.TenantId);
        Assert.Equal(1L, await database.CountAsync("ksscp.Registry"));
        Assert.Equal(1L, await database.CountAsync("ksscp.RegistryHistory"));
    }

    [AzureSqlFact]
    public async Task Sql_history_failure_rolls_back_create_and_update()
    {
        await using var database = await LocalRegistryDatabase.CreateAsync();
        var tenant = Guid.NewGuid();
        var events = new InMemoryKsscpEventSink();
        var registry = database.Registry<TenantRecord>(tenant, "tenant", events);
        await registry.PutVersionedAsync("existing", Tenant(), 0, "create", "create");
        await database.ExecuteAsync("""
            CREATE TRIGGER ksscp.RejectTestHistory ON ksscp.RegistryHistory AFTER INSERT AS
            THROW 51002,'Synthetic history insertion failure',1;
            """);
        var updateFailure = await Assert.ThrowsAsync<SqlException>(() => registry.PutVersionedAsync("existing", Tenant() with { Active = false }, 1, "update", "update"));
        var createFailure = await Assert.ThrowsAsync<SqlException>(() => registry.PutVersionedAsync("new", Tenant(), 0, "new", "new"));
        Assert.Equal(51002, updateFailure.Number);
        Assert.Equal(51002, createFailure.Number);
        Assert.True((await registry.GetAsync("existing"))!.Active);
        Assert.Equal(1L, await database.VersionAsync(tenant, "tenant", "existing"));
        Assert.Null(await registry.GetAsync("new"));
        Assert.Equal(new long[] { 1 }, await database.HistoryVersionsAsync(tenant, "tenant", "existing"));
        Assert.Equal(2, events.Events.Count(evt => evt.EventType == "KRPT.REGISTRY.SQL_WRITE_FAILED"));
        Assert.Single(events.Events, evt => evt.EventType != "KRPT.REGISTRY.SQL_WRITE_FAILED");
    }

    [AzureSqlFact]
    public async Task Sql_tenant_registry_and_binary_keys_are_isolated_across_restarts()
    {
        await using var database = await LocalRegistryDatabase.CreateAsync();
        var tenant = Guid.NewGuid();
        var otherTenant = Guid.NewGuid();
        var registry = database.Registry<TenantRecord>(tenant, "tenant");
        foreach (var key in new[] { "id", "ID", "\u00e9", "e\u0301" })
            await registry.PutVersionedAsync(key, Tenant() with { InstitutionId = key }, 0,
                Convert.ToHexString(System.Text.Encoding.UTF8.GetBytes(key)), "scope");
        await database.Registry<TenantRecord>(otherTenant, "tenant").PutVersionedAsync("id", Tenant() with { InstitutionId = "other-tenant" }, 0, "id", "scope");
        await database.Registry<TenantRecord>(tenant, "Tenant").PutVersionedAsync("id", Tenant() with { InstitutionId = "other-registry" }, 0, "id", "scope");
        var restarted = database.Registry<TenantRecord>(tenant, "tenant");
        Assert.Equal(4, (await restarted.ListAsync()).Count);
        foreach (var key in new[] { "id", "ID", "\u00e9", "e\u0301" })
            Assert.Equal(key, (await restarted.GetAsync(key))!.InstitutionId);
        Assert.Equal("other-tenant", (await database.Registry<TenantRecord>(otherTenant, "tenant").GetAsync("id"))!.InstitutionId);
        Assert.Equal("other-registry", (await database.Registry<TenantRecord>(tenant, "Tenant").GetAsync("id"))!.InstitutionId);
        Assert.Null(await database.Registry<TenantRecord>(Guid.NewGuid(), "tenant").GetAsync("id"));
        Assert.Null(await database.Registry<TenantRecord>(tenant, "absent").GetAsync("id"));
    }

    [AzureSqlFact]
    public async Task Sql_readiness_checks_real_schema_and_expected_database()
    {
        await using var database = await LocalRegistryDatabase.CreateAsync();
        var registry = database.Registry<TenantRecord>(Guid.NewGuid(), "tenant");
        await registry.VerifyReadyAsync(database.Name);
        await Assert.ThrowsAsync<InvalidOperationException>(() => registry.VerifyReadyAsync("not-this-database"));
        await database.ExecuteAsync("ALTER TABLE ksscp.RegistryHistory DROP CONSTRAINT TestOperationUniqueness");
        await Assert.ThrowsAsync<InvalidOperationException>(() => registry.VerifyReadyAsync(database.Name));
    }

    private static TenantRecord Tenant() => new() { TenantId = "tenant", InstitutionId = "institution" };

    private static CertificateRecord Certificate() => new()
    {
        Thumbprint = "certificate", Subject = "synthetic-subject", Issuer = "synthetic-issuer",
        NotBefore = DateTimeOffset.UnixEpoch, NotAfter = DateTimeOffset.UnixEpoch.AddYears(100)
    };

    private sealed class LocalRegistryDatabase(string name) : IAsyncDisposable
    {
        // Disposable Azure SQL (Basic) database on the KoreNet test server; Entra token auth
        // (az login locally, Workload Identity in-cluster). Replaces the former LocalDB fixture.
        private const string ServerVariable = "KORENET_SQL_TEST_SERVER";
        private const string DefaultServer = "korenet-sql-san-prod.database.windows.net";
        private static readonly string MasterConnection = Build("master");
        public string ConnectionString { get; } = Build(name);

        public static bool IsConfigured =>
            Environment.GetEnvironmentVariable("KORENET_RUN_AZURE_SQL_TESTS") == "true" ||
            !string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable(ServerVariable));

        private static string Build(string database)
        {
            var server = Environment.GetEnvironmentVariable(ServerVariable);
            if (string.IsNullOrWhiteSpace(server)) server = DefaultServer;
            if (!server.EndsWith(".database.windows.net", StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException($"{ServerVariable} must be an Azure SQL FQDN.");
            return new SqlConnectionStringBuilder
            {
                DataSource = $"tcp:{server},1433",
                InitialCatalog = database,
                Authentication = SqlAuthenticationMethod.ActiveDirectoryDefault,
                Encrypt = SqlConnectionEncryptOption.Mandatory,
                TrustServerCertificate = false,
                ConnectTimeout = 30,
            }.ConnectionString;
        }

        public static async Task<LocalRegistryDatabase> CreateAsync()
        {
            if (!IsConfigured)
                throw new InvalidOperationException("Azure SQL registry tests require explicit opt-in before any database connection or creation.");
            var database = new LocalRegistryDatabase("KsscpRegistryTest_" + Guid.NewGuid().ToString("N"));
            await using var master = new SqlConnection(MasterConnection);
            await master.OpenAsync();
            await using var create = master.CreateCommand();
            create.CommandText = $"CREATE DATABASE [{database.Name}] (EDITION = 'Basic', SERVICE_OBJECTIVE = 'Basic', MAXSIZE = 100 MB)";
            create.CommandTimeout = 120;
            await create.ExecuteNonQueryAsync();
            Console.WriteLine(JsonSerializer.Serialize(new
            {
                eventType = "KSSCP_TEST_DATABASE_CREATED", resourceName = database.Name,
                correlationId = database.Name["KsscpRegistryTest_".Length..],
                timestampUtc = DateTimeOffset.UtcNow
            }));
            try
            {
                await database.WaitUntilOnlineAsync();
                await using var connection = new SqlConnection(database.ConnectionString);
                await connection.OpenAsync();
                await using var schema = connection.CreateCommand();
                schema.CommandText = """
                    EXEC('CREATE SCHEMA ksscp');
                    CREATE TABLE ksscp.Registry (
                        tenant_id uniqueidentifier NOT NULL,
                        registry varchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
                        id nvarchar(256) COLLATE Latin1_General_100_BIN2 NOT NULL,
                        payload nvarchar(max) NOT NULL,
                        version bigint NOT NULL,
                        PRIMARY KEY (tenant_id,registry,id));
                    CREATE TABLE ksscp.RegistryHistory (
                        tenant_id uniqueidentifier NOT NULL,
                        registry varchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
                        id nvarchar(256) COLLATE Latin1_General_100_BIN2 NOT NULL,
                        version bigint NOT NULL,
                        operation_id varchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
                        correlation_id nvarchar(256) NOT NULL,
                        payload_hash char(64) NOT NULL,
                        payload nvarchar(max) NOT NULL,
                        recorded_at datetimeoffset(7) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
                        PRIMARY KEY (tenant_id,registry,id,version),
                        CONSTRAINT TestOperationUniqueness UNIQUE (tenant_id,registry,operation_id));
                    """;
                await schema.ExecuteNonQueryAsync();
                return database;
            }
            catch
            {
                await database.DisposeAsync();
                throw;
            }
        }

        public string Name { get; } = name;

        // Azure provisions asynchronously; wait until the database accepts connections.
        private async Task WaitUntilOnlineAsync()
        {
            var deadline = DateTime.UtcNow.AddMinutes(5);
            while (true)
            {
                try
                {
                    await using var probe = new SqlConnection(ConnectionString);
                    await probe.OpenAsync();
                    return;
                }
                catch (SqlException) when (DateTime.UtcNow < deadline)
                {
                    await Task.Delay(TimeSpan.FromSeconds(5));
                }
            }
        }

        public MssqlKsscpRegistry<TRecord> Registry<TRecord>(Guid tenant, string registry,
            IKsscpEventSink? events = null) => new(registry, ConnectionString, tenant, events ?? new InMemoryKsscpEventSink());

        public async Task<long> VersionAsync(Guid tenant, string registry, string id)
        {
            await using var connection = new SqlConnection(ConnectionString);
            await connection.OpenAsync();
            await using var command = connection.CreateCommand();
            command.CommandText = "SELECT version FROM ksscp.Registry WHERE tenant_id=@tenant AND registry=@registry AND id=@id";
            command.Parameters.AddWithValue("@tenant", tenant);
            command.Parameters.AddWithValue("@registry", registry);
            command.Parameters.AddWithValue("@id", id);
            return (long)(await command.ExecuteScalarAsync())!;
        }

        public async Task ExecuteAsync(string sql)
        {
            await using var connection = new SqlConnection(ConnectionString);
            await connection.OpenAsync();
            await using var command = connection.CreateCommand();
            command.CommandText = sql;
            await command.ExecuteNonQueryAsync();
        }

        public async Task<long> CountAsync(string table)
        {
            await using var connection = new SqlConnection(ConnectionString);
            await connection.OpenAsync();
            await using var command = connection.CreateCommand();
            command.CommandText = table switch
            {
                "ksscp.Registry" => "SELECT COUNT_BIG(*) FROM ksscp.Registry",
                "ksscp.RegistryHistory" => "SELECT COUNT_BIG(*) FROM ksscp.RegistryHistory",
                _ => throw new ArgumentException("Unknown test table", nameof(table))
            };
            return (long)(await command.ExecuteScalarAsync())!;
        }

        public async Task<long[]> HistoryVersionsAsync(Guid tenant, string registry, string id)
        {
            await using var connection = new SqlConnection(ConnectionString);
            await connection.OpenAsync();
            await using var command = connection.CreateCommand();
            command.CommandText = "SELECT version FROM ksscp.RegistryHistory WHERE tenant_id=@tenant AND registry=@registry AND id=@id ORDER BY version";
            command.Parameters.AddWithValue("@tenant", tenant);
            command.Parameters.AddWithValue("@registry", registry);
            command.Parameters.AddWithValue("@id", id);
            var versions = new List<long>();
            await using var reader = await command.ExecuteReaderAsync();
            while (await reader.ReadAsync()) versions.Add(reader.GetInt64(0));
            return versions.ToArray();
        }

        public async ValueTask DisposeAsync()
        {
            SqlConnection.ClearAllPools();
            await using var master = new SqlConnection(MasterConnection);
            await master.OpenAsync();
            await using var command = master.CreateCommand();
            command.CommandText = $"DROP DATABASE IF EXISTS [{Name}]";
            command.CommandTimeout = 120;
            for (var attempt = 0; ; attempt++)
            {
                try
                {
                    await command.ExecuteNonQueryAsync();
                    Console.WriteLine(JsonSerializer.Serialize(new
                    {
                        eventType = "KSSCP_TEST_DATABASE_DROP_SUCCEEDED", resourceName = Name,
                        correlationId = Name["KsscpRegistryTest_".Length..],
                        timestampUtc = DateTimeOffset.UtcNow
                    }));
                    return;
                }
                catch (SqlException) when (attempt < 11) { await Task.Delay(TimeSpan.FromSeconds(5)); }
            }
        }
    }
}

/// <summary>Runs only when an Azure SQL test server is configured.</summary>
public sealed class AzureSqlFactAttribute : FactAttribute
{
    public AzureSqlFactAttribute()
    {
        if (Environment.GetEnvironmentVariable("KORENET_RUN_AZURE_SQL_TESTS") != "true" &&
            string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("KORENET_SQL_TEST_SERVER")))
            Skip = "Set KORENET_RUN_AZURE_SQL_TESTS=true (or KORENET_SQL_TEST_SERVER) to run the Azure SQL registry regression.";
    }
}

public sealed class AzureSqlTheoryAttribute : TheoryAttribute
{
    public AzureSqlTheoryAttribute()
    {
        if (Environment.GetEnvironmentVariable("KORENET_RUN_AZURE_SQL_TESTS") != "true" &&
            string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("KORENET_SQL_TEST_SERVER")))
            Skip = "Set KORENET_RUN_AZURE_SQL_TESTS=true (or KORENET_SQL_TEST_SERVER) to run the Azure SQL registry regression.";
    }
}