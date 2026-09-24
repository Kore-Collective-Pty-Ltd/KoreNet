using System.Text.Json;
using KoreNet.Common.Krpt;
using KoreReconcile.Core.Validation;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptReconHandlerTests
{
    internal sealed class AuditSink : IKrptReconAuditSink
    {
        public List<KrptReconAudit> Events { get; } = [];
        public List<CancellationToken> Tokens { get; } = [];
        public int FailOnCall { get; init; }
        public Action<KrptReconAudit>? OnPublish { get; init; }
        public Task PublishAsync(KrptReconAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            if (Events.Count + 1 == FailOnCall) throw new IOException("Audit unavailable");
            Events.Add(audit);
            Tokens.Add(ct);
            OnPublish?.Invoke(audit);
            return Task.CompletedTask;
        }
    }

    internal static SnapshotComparisonRequest Request(string amount = "10.00")
    {
        var start = new DateTimeOffset(2026, 1, 1, 0, 0, 0, TimeSpan.Zero);
        var source = new ReconciliationSnapshot("tenant", "entity", "private-source", "private-reference",
            start, start.AddDays(1), start.AddDays(1), true, "USD", [new("private-id", "private-key", "10.00")]);
        return new("correlation", "cause", "tenant", "entity", "USD", start.AddDays(1), "0.01", "policy",
            source, source with { EvidenceReference = "private-other", Records = [new("private-other-id", "private-key", amount)] });
    }

    internal static KrptEnvelope Envelope(SnapshotComparisonRequest request, bool expectMatch) =>
        KrptConformanceTests.EnvelopeFor(KrptConformanceTests.LoadRegistry().Get(
            expectMatch ? KrptReconMatchHandler.Id : KrptReconMismatchHandler.Id), KrptExecutionMode.Reconcile) with
        {
            CorrelationId = request.CorrelationId, CausationId = request.CausationId,
            OrganizationId = request.OrganizationId, EntityId = request.EntityId, CreatedAt = request.EvaluatedAtUtc,
        };

    [Theory]
    [InlineData(true, "10.00", true)]
    [InlineData(true, "10.01", true)]
    [InlineData(true, "10.02", false)]
    [InlineData(false, "10.00", false)]
    [InlineData(false, "10.02", true)]
    public async Task Canonical_dispatch_asserts_full_comparison_without_claiming_settlement(bool expectMatch, string amount, bool supported)
    {
        var request = Request(amount);
        var audit = new AuditSink();
        IKrptTriggerHandler handler = expectMatch ? new KrptReconMatchHandler(request, audit) : new KrptReconMismatchHandler(request, audit);
        var dispatcher = new KrptDispatcher(KrptConformanceTests.LoadRegistry(), [handler]);
        var result = await dispatcher.DispatchAsync(Envelope(request, expectMatch));
        Assert.Equal(supported, result.Executed);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.Equal(supported, detail.RootElement.GetProperty("assertionSupported").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("settlementVerified").GetBoolean());
        Assert.DoesNotContain("private", result.Detail + JsonSerializer.Serialize(audit.Events));
        Assert.Equal(2, audit.Events.Count);
        Assert.All(audit.Events, entry => Assert.Equal(request.CorrelationId, entry.CorrelationId));
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task One_sided_empty_refuses_match_supports_mismatch_with_untrusted_aggregate_counts(bool internalEmpty)
    {
        var request = Request();
        request = internalEmpty
            ? request with { Internal = request.Internal with { Records = [] } }
            : request with { External = request.External with { Records = [] } };
        foreach (var expectMatch in new[] { true, false })
        {
            var audit = new AuditSink();
            IKrptTriggerHandler handler = expectMatch
                ? new KrptReconMatchHandler(request, audit)
                : new KrptReconMismatchHandler(request, audit);
            var dispatcher = new KrptDispatcher(KrptConformanceTests.LoadRegistry(), [handler]);
            var result = await dispatcher.DispatchAsync(Envelope(request, expectMatch))
                .WaitAsync(KrptTestTimeouts.HarnessGuard);
            Assert.Equal(!expectMatch, result.Executed);
            using var detail = JsonDocument.Parse(result.Detail!);
            var root = detail.RootElement;
            Assert.Equal(!expectMatch, root.GetProperty("assertionSupported").GetBoolean());
            Assert.False(root.GetProperty("matched").GetBoolean());
            Assert.Equal(internalEmpty ? 0 : 1, root.GetProperty("internalCount").GetInt32());
            Assert.Equal(internalEmpty ? 1 : 0, root.GetProperty("externalCount").GetInt32());
            Assert.Equal(0, root.GetProperty("matchedCount").GetInt32());
            Assert.Equal(1, root.GetProperty("breakCount").GetInt32());
            Assert.Equal("supplied-snapshot-comparison", root.GetProperty("scope").GetString());
            Assert.Equal("caller-supplied-unverified", root.GetProperty("provenance").GetString());
            foreach (var flag in new[] { "sourceAuthenticityVerified", "sourceCompletenessVerified", "tolerancePolicyVerified", "settlementVerified" })
                Assert.False(root.GetProperty(flag).GetBoolean());
            var expectedStatus = expectMatch ? "ASSERTION_NOT_SUPPORTED" : "MISMATCH_SUPPORTED";
            Assert.Equal(expectedStatus, root.GetProperty("status").GetString());
            Assert.Equal(2, audit.Events.Count);
            Assert.Equal(expectedStatus, audit.Events[^1].Status);
            Assert.DoesNotContain("private", result.Detail + JsonSerializer.Serialize(audit.Events));
        }
    }

    [Fact]
    public async Task Invalid_evidence_and_context_cannot_succeed()
    {
        var request = Request("NaN");
        var audit = new AuditSink();
        var handler = new KrptReconMatchHandler(request, audit);
        Assert.False((await handler.HandleAsync(Envelope(request, true))).Executed);
        Assert.Equal("INVALID_EVIDENCE", audit.Events[^1].Status);
        Assert.False((await handler.HandleAsync(Envelope(request, true) with { OrganizationId = "other" })).Executed);
        Assert.Equal("CONTEXT_MISMATCH", audit.Events[^1].Status);
    }

    [Fact]
    public async Task Unsupported_modes_and_missing_audit_fail_closed()
    {
        var request = Request();
        foreach (var mode in Enum.GetValues<KrptExecutionMode>().Where(mode => mode != KrptExecutionMode.Reconcile))
        {
            var audit = new AuditSink();
            Assert.False((await new KrptReconMatchHandler(request, audit).HandleAsync(Envelope(request, true) with { ExecutionMode = mode })).Executed);
            Assert.Equal("UNSUPPORTED_MODE", Assert.Single(audit.Events).Status);
        }
        await Assert.ThrowsAsync<IOException>(() => new KrptReconMatchHandler(request, new AuditSink { FailOnCall = 1 }).HandleAsync(Envelope(request, true)));
        await Assert.ThrowsAsync<IOException>(() => new KrptReconMatchHandler(request, new AuditSink { FailOnCall = 2 }).HandleAsync(Envelope(request, true)));
    }

    [Fact]
    public async Task Cancellation_closes_audit_and_preserves_caller_token()
    {
        using var cancellation = new CancellationTokenSource();
        var audit = new AuditSink { OnPublish = entry => { if (entry.Status == "COMPARING") cancellation.Cancel(); } };
        var request = Request();
        var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            new KrptReconMatchHandler(request, audit).HandleAsync(Envelope(request, true), cancellation.Token));
        Assert.Equal(cancellation.Token, error.CancellationToken);
        Assert.Equal("CANCELLED", audit.Events[^1].Status);
        Assert.NotEqual(cancellation.Token, audit.Tokens[^1]);
        Assert.True(audit.Tokens[^1].CanBeCanceled);
        Assert.False(audit.Tokens[^1].IsCancellationRequested);
    }

    [Fact]
    public async Task Handler_copies_input_records_before_dispatch()
    {
        var request = Request();
        var records = request.External.Records.ToArray();
        request = request with { External = request.External with { Records = records } };
        var handler = new KrptReconMatchHandler(request, new AuditSink());
        records[0] = records[0] with { Amount = "999" };
        Assert.True((await handler.HandleAsync(Envelope(request, true))).Executed);
    }
}