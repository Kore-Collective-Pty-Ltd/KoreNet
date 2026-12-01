using Common.Fabric.SettlementTruth;
using Xunit;

namespace Common.Fabric.Tests.SettlementTruth;

/// <summary>
/// W4 durable guard stores: JSONL append-only persistence behind the existing
/// guard interfaces. Verifies reload-on-init survival, append/fsync semantics,
/// and the production fail-closed posture.
/// </summary>
[Collection("PaymentTruthStoreEnv")]
public sealed class PaymentTruthDurableStoresTests : IDisposable
{
    private static readonly DateTimeOffset Now = new(2026, 8, 18, 12, 0, 0, TimeSpan.Zero);
    private static readonly PaymentIdentity Payment = new("pay-durable-1", 500.00m, "ZAR", "uetr-d1");
    private readonly string _dir = Path.Combine(Path.GetTempPath(), "ptd-" + Guid.NewGuid().ToString("N"));

    public void Dispose()
    {
        try { Directory.Delete(_dir, recursive: true); } catch { /* best effort */ }
    }

    private string PathFor(string name) => Path.Combine(_dir, name);

    // ---------- Evidence register durability ----------

    [Fact]
    public async Task EvidenceRegister_SurvivesRestart()
    {
        var path = PathFor("evidence.jsonl");
        var first = new DurableSettlementEvidenceRegister(new MemorySettlementEvidenceRegister(), path);
        var accepted = await first.RecordAsync(Fact("f-1", SettlementEvidenceClass.RailSettlement), Payment);
        Assert.True(accepted.Accepted);

        // "Restart": brand-new inner core + decorator over the same file.
        var second = new DurableSettlementEvidenceRegister(new MemorySettlementEvidenceRegister(), path);
        var facts = await second.GetFactsAsync(Payment.PaymentId);
        var projection = await second.ProjectAsync(Payment.PaymentId);

        Assert.Single(facts);
        Assert.Equal("f-1", facts[0].FactId);
        Assert.True(projection.RailSettled);
        Assert.True(projection.PartialOutcome);
    }

    [Fact]
    public async Task EvidenceRegister_DuplicateFactIdRejected_AcrossRestart()
    {
        var path = PathFor("evidence.jsonl");
        var first = new DurableSettlementEvidenceRegister(new MemorySettlementEvidenceRegister(), path);
        await first.RecordAsync(Fact("f-dup", SettlementEvidenceClass.RailSettlement), Payment);

        var second = new DurableSettlementEvidenceRegister(new MemorySettlementEvidenceRegister(), path);
        var dup = await second.RecordAsync(Fact("f-dup", SettlementEvidenceClass.RailSettlement), Payment);

        Assert.False(dup.Accepted);
        Assert.Equal("DUPLICATE_FACT", dup.Code);
    }

    // ---------- Decision ledger durability ----------

    [Fact]
    public async Task DecisionLedger_SurvivesRestart_AndStaysFailClosed()
    {
        var path = PathFor("decisions.jsonl");
        var first = new DurableInternalOutcomeDecisionLedger(
            new MemoryInternalOutcomeDecisionLedger(new FixedTimeProvider(Now)), path);
        var record = await first.DecideAsync(Request("pay-durable-1"));
        Assert.Equal(PaymentTruthDecision.AcceptForPurpose, record.Decision);

        var second = new DurableInternalOutcomeDecisionLedger(
            new MemoryInternalOutcomeDecisionLedger(new FixedTimeProvider(Now)), path);

        // Advancement authorisation survives restart.
        var verdict = await second.AuthorizeAdvancementAsync("pay-durable-1", "INTERNAL_CREDIT", "FORWARD_TO_RAIL");
        Assert.True(verdict.Allowed);
        Assert.Equal(record.DecisionRecordId, verdict.DecisionId);

        // An unknown payment still fails closed after restart.
        var denied = await second.AuthorizeAdvancementAsync("pay-unknown", "INTERNAL_CREDIT", "FORWARD_TO_RAIL");
        Assert.False(denied.Allowed);
        Assert.Equal("NO_DECISION_FAIL_CLOSED", denied.Code);
    }

    // ---------- Atomicity guard durability ----------

    [Fact]
    public async Task AtomicityGuard_SurvivesRestart_PreservesIndeterminate()
    {
        var path = PathFor("atomicity.jsonl");
        var plan = new AtomicOperationPlan("op-d1", "pay-durable-1",
        [
            new AtomicLegPlan("leg-internal", "Internal leg", Irreversible: false),
            new AtomicLegPlan("leg-external", "External leg", Irreversible: true)
        ]);

        var first = new DurableAtomicityGuard(new MemoryAtomicityGuard(new FixedTimeProvider(Now)), path);
        await first.RegisterOperationAsync(plan);
        await first.RecordLegStateAsync("op-d1", "leg-external", AtomicLegState.Submitted);
        await first.RecordLegStateAsync("op-d1", "leg-external", AtomicLegState.Indeterminate);

        var second = new DurableAtomicityGuard(new MemoryAtomicityGuard(new FixedTimeProvider(Now)), path);
        var outcome = await second.EvaluateAsync("op-d1");

        Assert.Equal(AtomicCommitStatus.Indeterminate, outcome.Status);
        Assert.True(outcome.Indeterminate);
        Assert.True(outcome.RequiresRecoveryCoordination);
    }

    // ---------- Duplicate execution guard durability (the headline fix) ----------

    [Fact]
    public async Task DuplicateExecutionGuard_SurvivesRestart_CompletedStaysBlocked()
    {
        var path = PathFor("dedupe.jsonl");
        var identity = new PaymentExecutionIdentity("pay-durable-1", "hash-abc");

        var first = new DurableDuplicateExecutionGuard(new MemoryDuplicateExecutionGuard(new FixedTimeProvider(Now)), path);
        var granted = await first.TryBeginAsync(identity, "exec-1", "agent-a");
        Assert.True(granted.Granted);
        Assert.True(await first.MarkCompletedAsync("exec-1", "ev-bank-credit"));

        // Restart: a failover peer must still see the completed execution.
        var second = new DurableDuplicateExecutionGuard(new MemoryDuplicateExecutionGuard(new FixedTimeProvider(Now)), path);
        var retry = await second.TryBeginAsync(identity, "exec-2", "agent-b");

        Assert.False(retry.Granted);
        Assert.Equal("DUPLICATE_COMPLETED", retry.Code);
        Assert.Equal("exec-1", retry.ExecutionId);
    }

    [Fact]
    public async Task DuplicateExecutionGuard_SurvivesRestart_IndeterminateStaysBlocked()
    {
        var path = PathFor("dedupe.jsonl");
        var identity = new PaymentExecutionIdentity("pay-durable-1", "hash-abc");

        var first = new DurableDuplicateExecutionGuard(new MemoryDuplicateExecutionGuard(new FixedTimeProvider(Now)), path);
        await first.TryBeginAsync(identity, "exec-1", "agent-a");
        Assert.True(await first.MarkIndeterminateAsync("exec-1"));

        var second = new DurableDuplicateExecutionGuard(new MemoryDuplicateExecutionGuard(new FixedTimeProvider(Now)), path);
        var resubmit = await second.TryBeginAsync(identity, "exec-2", "agent-a");

        Assert.False(resubmit.Granted);
        Assert.Equal("INDETERMINATE_RESUBMISSION_BLOCKED", resubmit.Code);
    }

    // ---------- Settlement execution guard durability ----------

    [Fact]
    public void SettlementExecutionGuard_SurvivesRestart()
    {
        var path = PathFor("exec-guard.jsonl");
        var first = new DurableSettlementExecutionGuard(new MemorySettlementExecutionGuard(), path);
        Assert.True(first.TryBegin("pay-x", out _));
        first.MarkCompleted("pay-x");

        var second = new DurableSettlementExecutionGuard(new MemorySettlementExecutionGuard(), path);
        var again = second.TryBegin("pay-x", out var record);

        Assert.False(again);
        Assert.Equal("Completed", record.Status);
    }

    // ---------- Resolver posture ----------

    [Fact]
    public void Resolver_NoPath_NonProduction_ReturnsMemoryBacked()
    {
        var previous = Environment.GetEnvironmentVariable("KORENET_PAYMENT_TRUTH_STORE_DIR");
        try
        {
            Environment.SetEnvironmentVariable("KORENET_PAYMENT_TRUTH_STORE_DIR", null);
            Environment.SetEnvironmentVariable("DOTNET_ENVIRONMENT", "Development");

            var register = PaymentTruthStores.ResolveEvidenceRegister();
            Assert.IsType<MemorySettlementEvidenceRegister>(register);
        }
        finally
        {
            Environment.SetEnvironmentVariable("KORENET_PAYMENT_TRUTH_STORE_DIR", previous);
            Environment.SetEnvironmentVariable("DOTNET_ENVIRONMENT", null);
        }
    }

    [Fact]
    public void Resolver_PathConfigured_ReturnsDurable()
    {
        var previous = Environment.GetEnvironmentVariable("KORENET_PAYMENT_TRUTH_STORE_DIR");
        try
        {
            Environment.SetEnvironmentVariable("KORENET_PAYMENT_TRUTH_STORE_DIR", _dir);
            var register = PaymentTruthStores.ResolveEvidenceRegister();
            var journalBacked = Assert.IsType<JournalSettlementEvidenceRegister>(register);
            Assert.IsType<DurableSettlementEvidenceRegister>(journalBacked.Inner);
        }
        finally
        {
            Environment.SetEnvironmentVariable("KORENET_PAYMENT_TRUTH_STORE_DIR", previous);
        }
    }

    [Fact]
    public void Resolver_ProductionWithoutPath_FailsClosed()
    {
        var previousDir = Environment.GetEnvironmentVariable("KORENET_PAYMENT_TRUTH_STORE_DIR");
        var previousEnv = Environment.GetEnvironmentVariable("DOTNET_ENVIRONMENT");
        try
        {
            Environment.SetEnvironmentVariable("KORENET_PAYMENT_TRUTH_STORE_DIR", null);
            Environment.SetEnvironmentVariable("DOTNET_ENVIRONMENT", "Production");

            var ex = Assert.Throws<InvalidOperationException>(() => PaymentTruthStores.ResolveDuplicateExecutionGuard());
            Assert.Contains("durable", ex.Message, StringComparison.OrdinalIgnoreCase);
        }
        finally
        {
            Environment.SetEnvironmentVariable("KORENET_PAYMENT_TRUTH_STORE_DIR", previousDir);
            Environment.SetEnvironmentVariable("DOTNET_ENVIRONMENT", previousEnv);
        }
    }

    // ---------- Facade resolution (env-driven, what the wave-3 statics use) ----------

    [Fact]
    public async Task InMemoryFacade_PicksUpDurableStore_WhenEnvConfigured()
    {
        var previous = Environment.GetEnvironmentVariable("KORENET_PAYMENT_TRUTH_STORE_DIR");
        try
        {
            Environment.SetEnvironmentVariable("KORENET_PAYMENT_TRUTH_STORE_DIR", _dir);

            var guard = new InMemoryDuplicateExecutionGuard(new FixedTimeProvider(Now));
            var identity = new PaymentExecutionIdentity("pay-facade", "hash-1");
            Assert.True((await guard.TryBeginAsync(identity, "exec-1", "agent-a")).Granted);
            await guard.MarkCompletedAsync("exec-1", "ev-1");

            // Simulate restart: a second facade over the same configured directory.
            var guard2 = new InMemoryDuplicateExecutionGuard(new FixedTimeProvider(Now));
            var retry = await guard2.TryBeginAsync(identity, "exec-2", "agent-b");
            Assert.False(retry.Granted);
            Assert.Equal("DUPLICATE_COMPLETED", retry.Code);
        }
        finally
        {
            Environment.SetEnvironmentVariable("KORENET_PAYMENT_TRUTH_STORE_DIR", previous);
        }
    }

    private static SettlementEvidenceFact Fact(string id, SettlementEvidenceClass cls) =>
        new(id, cls, Payment.PaymentId, Payment.Amount, Payment.Currency, "bank-authority",
            Authenticated: true, Authoritative: true, EvidenceEnvironment.PRODUCTION,
            Now.AddMinutes(-1), new string('b', 64), "corr-1");

    private static InternalOutcomeDecisionRequest Request(string paymentId) =>
        new(paymentId, "INTERNAL_CREDIT", ProposedInternalOutcome.InternallyCredited,
            ["RULE-INT-1"], "RULE-INT-1", "1.0.0", "ev-ref-1", "ops-decider", "FORWARD_TO_RAIL");

    private sealed class FixedTimeProvider(DateTimeOffset now) : TimeProvider
    {
        public override DateTimeOffset GetUtcNow() => now;
    }
}
