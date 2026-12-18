using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptConfigLoadedTests
{
    private const string Catalog = """
        {"schemaVersion":"1.0.0","domains":[{"id":"SYSTEM","defaults":{
        "kind":"EVENT","risk":"LOW","authorization":"SERVICE","mode":"OBSERVE",
        "auditClassification":"OPERATIONAL","dataClassification":"INTERNAL"},
        "triggers":[{"id":"KRPT.CONFIG.LOADED"}]}],"secret":"SENSITIVE_FIXTURE_NEVER_AUDIT"}
        """;

    [Fact]
    public async Task Actual_loader_preserves_observe_and_reports_dispatcher_integration_pending()
    {
        var path = Path.GetTempFileName();
        try
        {
            await File.WriteAllTextAsync(path, Catalog);
            var sink = new Sink();
            var control = new KrptConfigLoadedControl(path, Guid.NewGuid(), Guid.NewGuid(), Guid.NewGuid(), sink);
            var result = await control.LoadAsync();
            Assert.Equal(1, result.Registry.Count);
            Assert.Equal(KrptExecutionMode.Observe, result.Registry.Get(KrptConfigLoadedHandler.Id).Mode);
            Assert.False(result.Dispatch.Executed);
            Assert.Equal(KrptRefusalReason.ObserveMode, result.Dispatch.Refusal);
            Assert.Equal("DISPATCH_REFUSED", Assert.Single(sink.Audits).Status);
            Assert.DoesNotContain("SENSITIVE_FIXTURE_NEVER_AUDIT", JsonSerializer.Serialize(sink.Audits));
            Assert.Same(result, await control.LoadAsync());
            Assert.Single(sink.Audits);
        }
        finally { File.Delete(path); }
    }

    [Theory]
    [InlineData("{SENSITIVE_FIXTURE_NEVER_AUDIT")]
    [InlineData("")]
    [InlineData("{\"schemaVersion\":\"SENSITIVE_FIXTURE_NEVER_AUDIT\",\"domains\":[]}")]
    public async Task Failed_load_never_emits_loaded_or_raw_exception(string json)
    {
        var path = Path.GetTempFileName();
        try
        {
            await File.WriteAllTextAsync(path, json);
            var sink = new Sink();
            var control = new KrptConfigLoadedControl(path, Guid.NewGuid(), Guid.NewGuid(), Guid.NewGuid(), sink);
            var error = await Assert.ThrowsAsync<InvalidOperationException>(() => control.LoadAsync());
            Assert.Null(error.InnerException);
            Assert.DoesNotContain("SENSITIVE_FIXTURE_NEVER_AUDIT", error.ToString());
            Assert.Equal("LOAD_OR_AUDIT_FAILED", Assert.Single(sink.Audits).Status);
            Assert.DoesNotContain("SENSITIVE_FIXTURE_NEVER_AUDIT", JsonSerializer.Serialize(sink.Audits));
        }
        finally { File.Delete(path); }
    }

    private sealed class Sink : IKrptConfigLoadedAuditSink
    {
        public List<KrptConfigLoadedAudit> Audits { get; } = [];
        public bool Fail { get; set; }
        public Task PublishAsync(KrptConfigLoadedAudit audit, CancellationToken ct)
        {
            Audits.Add(audit);
            if (Fail) throw new IOException("SENSITIVE_FIXTURE_NEVER_AUDIT");
            return Task.CompletedTask;
        }
    }

    [Fact]
    public async Task Real_receipt_records_loaded_counts_and_causal_identity_without_values()
    {
        var path = Path.GetTempFileName();
        try
        {
            await File.WriteAllTextAsync(path, Catalog);
            var sink = new Sink();
            var tenant = Guid.NewGuid();
            var correlation = Guid.NewGuid();
            var causation = Guid.NewGuid();
            var load = await new KrptConfigLoadedControl(path, tenant, correlation, causation, sink).LoadAsync();
            sink.Audits.Clear();
            var handler = new KrptConfigLoadedHandler(load.Snapshot, sink);
            var results = await Task.WhenAll(Enumerable.Range(0, 20)
                .Select(_ => handler.HandleAsync(load.Snapshot.Envelope)));
            Assert.All(results, result => Assert.True(result.Executed));
            var audit = Assert.Single(sink.Audits);
            Assert.Equal("CATALOG_LOADED", audit.Status);
            Assert.Equal(tenant, audit.TenantId);
            Assert.Equal(correlation.ToString("D"), audit.CorrelationId);
            Assert.Equal(causation.ToString("D"), audit.CausationId);
            Assert.Equal(load.Snapshot.Envelope.SourceEventId, audit.SourceEventId);
            Assert.Equal(1, audit.TriggerCount);
            Assert.Equal("1.0.0", audit.SchemaVersion);
            Assert.Equal(Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(Catalog))).ToLowerInvariant(),
                audit.ContentSha256);
            Assert.DoesNotContain("SENSITIVE_FIXTURE_NEVER_AUDIT", JsonSerializer.Serialize(audit));
            Assert.DoesNotContain(path, JsonSerializer.Serialize(audit));
            Assert.DoesNotContain("secret", results[0].Detail!);
        }
        finally { File.Delete(path); }
    }

    [Theory]
    [InlineData("tenant")]
    [InlineData("source")]
    [InlineData("mode")]
    [InlineData("entity")]
    [InlineData("copy")]
    public async Task Caller_envelope_cannot_claim_loader_evidence(string mutation)
    {
        var path = Path.GetTempFileName();
        try
        {
            await File.WriteAllTextAsync(path, Catalog);
            var sink = new Sink();
            var load = await new KrptConfigLoadedControl(path, Guid.NewGuid(), Guid.NewGuid(), Guid.NewGuid(), sink).LoadAsync();
            sink.Audits.Clear();
            var envelope = mutation switch
            {
                "tenant" => load.Snapshot.Envelope with { OrganizationId = Guid.NewGuid().ToString() },
                "source" => load.Snapshot.Envelope with { SourceSystem = "caller" },
                "mode" => load.Snapshot.Envelope with { ExecutionMode = KrptExecutionMode.LiveExecution },
                "entity" => load.Snapshot.Envelope with { EntityId = "other" },
                _ => load.Snapshot.Envelope with { },
            };
            var result = await new KrptConfigLoadedHandler(load.Snapshot, sink).HandleAsync(envelope);
            Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
            Assert.Empty(sink.Audits);
        }
        finally { File.Delete(path); }
    }

    [Theory]
    [InlineData(-1)]
    [InlineData(301)]
    public async Task Stale_or_future_receipt_is_not_loaded_success(int ageSeconds)
    {
        var path = Path.GetTempFileName();
        try
        {
            await File.WriteAllTextAsync(path, Catalog);
            var sink = new Sink();
            var clock = new Clock(DateTimeOffset.Parse("2026-09-14T00:00:00Z"));
            var load = await new KrptConfigLoadedControl(path, Guid.NewGuid(), Guid.NewGuid(), Guid.NewGuid(), sink, clock).LoadAsync();
            sink.Audits.Clear();
            clock.Now = clock.Now.AddSeconds(ageSeconds);
            var result = await new KrptConfigLoadedHandler(load.Snapshot, sink, clock).HandleAsync(load.Snapshot.Envelope);
            Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
            Assert.Empty(sink.Audits);
        }
        finally { File.Delete(path); }
    }

    [Fact]
    public async Task Ambiguous_audit_failure_is_sanitized_and_not_replayed()
    {
        var path = Path.GetTempFileName();
        try
        {
            await File.WriteAllTextAsync(path, Catalog);
            var sink = new Sink();
            var load = await new KrptConfigLoadedControl(path, Guid.NewGuid(), Guid.NewGuid(), Guid.NewGuid(), sink).LoadAsync();
            sink.Audits.Clear();
            sink.Fail = true;
            var handler = new KrptConfigLoadedHandler(load.Snapshot, sink);
            var first = await Assert.ThrowsAsync<InvalidOperationException>(() => handler.HandleAsync(load.Snapshot.Envelope));
            var second = await Assert.ThrowsAsync<InvalidOperationException>(() => handler.HandleAsync(load.Snapshot.Envelope));
            Assert.Same(first, second);
            Assert.Null(first.InnerException);
            Assert.DoesNotContain("SENSITIVE_FIXTURE_NEVER_AUDIT", first.ToString());
            Assert.Single(sink.Audits);
        }
        finally { File.Delete(path); }
    }

    [Fact]
    public async Task Oversize_file_and_missing_file_fail_closed()
    {
        var path = Path.GetTempFileName();
        try
        {
            await File.WriteAllTextAsync(path, new string(' ', KrptConfigLoadedControl.MaxBytes + 1));
            var sink = new Sink();
            var oversized = new KrptConfigLoadedControl(path, Guid.NewGuid(), Guid.NewGuid(), Guid.NewGuid(), sink);
            await Assert.ThrowsAsync<InvalidOperationException>(() => oversized.LoadAsync());
            File.Delete(path);
            var missing = new KrptConfigLoadedControl(path, Guid.NewGuid(), Guid.NewGuid(), Guid.NewGuid(), sink);
            await Assert.ThrowsAsync<InvalidOperationException>(() => missing.LoadAsync());
            Assert.All(sink.Audits, audit => Assert.Equal("LOAD_OR_AUDIT_FAILED", audit.Status));
        }
        finally { File.Delete(path); }
    }

    [Fact]
    public async Task Cancelled_caller_never_opens_file()
    {
        var sink = new Sink();
        var control = new KrptConfigLoadedControl("not-a-file", Guid.NewGuid(), Guid.NewGuid(), Guid.NewGuid(), sink);
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => control.LoadAsync(new CancellationToken(true)));
        Assert.Empty(sink.Audits);
    }

    [Fact]
    public void Missing_trusted_tenant_is_rejected_before_loading()
    {
        Assert.Throws<ArgumentException>(() => new KrptConfigLoadedControl("not-a-file", Guid.Empty,
            Guid.NewGuid(), Guid.NewGuid(), new Sink()));
    }

    private sealed class Clock(DateTimeOffset now) : TimeProvider
    {
        public DateTimeOffset Now { get; set; } = now;
        public override DateTimeOffset GetUtcNow() => Now;
    }

    [Theory]
    [InlineData("\"rbacRoles\":[\"operator\"]")]
    [InlineData("\"approvalPolicyKey\":\"additional-policy\"")]
    [InlineData("\"runbookId\":\"RB-ADDITIONAL-001\"")]
    public async Task Additional_policy_requirements_are_not_silently_ignored(string policy)
    {
        var path = Path.GetTempFileName();
        try
        {
            await File.WriteAllTextAsync(path, Catalog.Replace("{\"id\":\"KRPT.CONFIG.LOADED\"}",
                "{\"id\":\"KRPT.CONFIG.LOADED\"," + policy + "}"));
            var sink = new Sink();
            var control = new KrptConfigLoadedControl(path, Guid.NewGuid(), Guid.NewGuid(), Guid.NewGuid(), sink);
            await Assert.ThrowsAsync<InvalidOperationException>(() => control.LoadAsync());
            Assert.Equal("LOAD_OR_AUDIT_FAILED", Assert.Single(sink.Audits).Status);
        }
        finally { File.Delete(path); }
    }
}