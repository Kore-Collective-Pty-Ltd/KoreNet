using Common.Fabric.SettlementTruth;
using Xunit;

namespace Common.Fabric.Tests.SettlementTruth;

/// <summary>
/// These tests mutate KORENET_PAYMENT_TRUTH_STORE_DIR / DOTNET_ENVIRONMENT,
/// which the guard facades read process-wide. DisableParallelization keeps
/// them from racing the other SettlementTruth suites that resolve guards
/// through <see cref="PaymentTruthStores"/>.
/// </summary>
[CollectionDefinition("PaymentTruthStoreEnv", DisableParallelization = true)]
public sealed class PaymentTruthStoreEnvCollection
{
}

/// <summary>
/// W5 shared settlement-fact journal: cross-module evidence exchange.
/// Simulates two modules (producer + consumer) as two independent
/// <see cref="JournalSettlementEvidenceRegister"/> instances over the same
/// journal directory — the same shape as two processes sharing
/// KORENET_PAYMENT_TRUTH_STORE_DIR.
/// </summary>
[Collection("PaymentTruthStoreEnv")]
public sealed class SettlementFactJournalTests : IDisposable
{
    private static readonly DateTimeOffset Now = new(2026, 8, 20, 12, 0, 0, TimeSpan.Zero);
    private readonly string _dir = Path.Combine(Path.GetTempPath(), "ptj-" + Guid.NewGuid().ToString("N"));

    public void Dispose()
    {
        try { Directory.Delete(_dir, recursive: true); } catch { /* best effort */ }
    }

    private static SettlementEvidenceFact Fact(
        string id, SettlementEvidenceClass cls, string paymentId = "pay-journal-1",
        decimal? amount = 500.00m, string? currency = "ZAR") =>
        new(id, cls, paymentId, amount, currency, "rail-module-a",
            Authenticated: cls is SettlementEvidenceClass.BeneficiaryCredit or SettlementEvidenceClass.EndToEndCompletion,
            Authoritative: true, EvidenceEnvironment.PRODUCTION,
            Now.AddMinutes(-1), new string('c', 64), "corr-journal");

    private JournalSettlementEvidenceRegister Producer() =>
        new(new MemorySettlementEvidenceRegister(), SettlementFactJournal.ForBaseDirectory(_dir));

    private JournalSettlementEvidenceRegister Consumer() =>
        new(new MemorySettlementEvidenceRegister(), SettlementFactJournal.ForBaseDirectory(_dir));

    // ---------- Round-trip: fact produced by module A is visible to module B ----------

    [Fact]
    public async Task Journal_RoundTrip_CrossModule_RailSettlementVisibleToConsumer()
    {
        var producer = Producer();
        var consumer = Consumer();

        // Consumer sees nothing before the fact exists — fail-closed baseline.
        var before = await consumer.ProjectAsync("pay-journal-1");
        Assert.False(before.RailSettled);
        Assert.False(before.DestinationPosted);
        Assert.False(before.PartialOutcome);

        var accepted = await producer.RecordAsync(
            Fact("fact-rail-1", SettlementEvidenceClass.RailSettlement),
            new PaymentIdentity("pay-journal-1", 500.00m, "ZAR", "uetr-j1"));
        Assert.True(accepted.Accepted);

        // A DIFFERENT register instance (different "module"/process) now sees it.
        var facts = await consumer.GetFactsAsync("pay-journal-1");
        Assert.Contains(facts, f => f.FactId == "fact-rail-1" && f.Class == SettlementEvidenceClass.RailSettlement);

        var projection = await consumer.ProjectAsync("pay-journal-1");
        Assert.True(projection.RailSettled);
        Assert.True(projection.PartialOutcome); // rail final, credit outstanding — never collapsed
        Assert.False(projection.BeneficiaryCredited);
        Assert.False(projection.EndToEndComplete);
    }

    [Fact]
    public async Task Journal_RoundTrip_DestinationPosting_And_UploaderRestart()
    {
        var producer = Producer();
        await producer.RecordAsync(
            Fact("fact-post-1", SettlementEvidenceClass.DestinationPosting),
            new PaymentIdentity("pay-journal-1", 500.00m, "ZAR"));

        // "Restart": brand-new register AND brand-new (uncached) journal instance over the same dir.
        var restartedConsumer = new JournalSettlementEvidenceRegister(
            new MemorySettlementEvidenceRegister(), SettlementFactJournal.Uncached(_dir));

        var projection = await restartedConsumer.ProjectAsync("pay-journal-1");
        Assert.True(projection.DestinationPosted);
        Assert.True(projection.PartialOutcome);
    }

    // ---------- Fail-closed: missing facts keep consumers blocked ----------

    [Fact]
    public async Task Journal_MissingFact_FailsClosed()
    {
        var consumer = Consumer();

        // No producer ever ran: every settlement class stays unrecorded.
        var projection = await consumer.ProjectAsync("pay-never-seen");
        Assert.False(projection.TransportAcknowledged);
        Assert.False(projection.RailSettled);
        Assert.False(projection.DestinationPosted);
        Assert.False(projection.BeneficiaryCredited);
        Assert.False(projection.EndToEndComplete);
        Assert.False(projection.PartialOutcome);
        Assert.Empty(await consumer.GetFactsAsync("pay-never-seen"));
    }

    [Fact]
    public async Task Journal_FactForOtherPayment_DoesNotLeak()
    {
        var producer = Producer();
        var consumer = Consumer();
        await producer.RecordAsync(
            Fact("fact-other", SettlementEvidenceClass.RailSettlement, paymentId: "pay-other"),
            new PaymentIdentity("pay-other", 500.00m, "ZAR"));

        var projection = await consumer.ProjectAsync("pay-journal-1");
        Assert.False(projection.RailSettled);
        Assert.Empty(await consumer.GetFactsAsync("pay-journal-1"));
    }

    [Fact]
    public async Task Journal_RejectedFact_NeverEntersJournal()
    {
        var producer = Producer();
        var consumer = Consumer();

        // Wrong payment identity → register rejects → nothing journaled.
        var rejected = await producer.RecordAsync(
            Fact("fact-bad", SettlementEvidenceClass.RailSettlement, paymentId: "pay-impostor"),
            new PaymentIdentity("pay-journal-1", 500.00m, "ZAR"));
        Assert.False(rejected.Accepted);
        Assert.Equal("PAYMENT_IDENTITY_MISMATCH", rejected.Code);

        Assert.Empty(await consumer.GetFactsAsync("pay-impostor"));
        Assert.Empty(await consumer.GetFactsAsync("pay-journal-1"));
    }

    // ---------- Evidence-class separation is preserved ----------

    [Fact]
    public async Task Journal_RailFact_DoesNotBecomeBeneficiaryCredit()
    {
        var producer = Producer();
        var consumer = Consumer();

        await producer.RecordAsync(
            Fact("fact-rail-only", SettlementEvidenceClass.RailSettlement),
            new PaymentIdentity("pay-journal-1", 500.00m, "ZAR"));

        var projection = await consumer.ProjectAsync("pay-journal-1");
        Assert.True(projection.RailSettled);
        Assert.False(projection.BeneficiaryCredited);
        Assert.False(projection.EndToEndComplete);
        Assert.True(projection.PartialOutcome);
    }

    // ---------- Facade path: what the real module statics use ----------

    [Fact]
    public async Task Facade_ProducerConsumer_ShareJournal_WhenEnvConfigured()
    {
        var previous = Environment.GetEnvironmentVariable("KORENET_PAYMENT_TRUTH_STORE_DIR");
        try
        {
            Environment.SetEnvironmentVariable("KORENET_PAYMENT_TRUTH_STORE_DIR", _dir);

            // Two independent facades = two modules (Ledger.Core guard static vs
            // PaymentFinality.Module guard static) resolving through
            // PaymentTruthStores on the same store directory.
            var moduleA = new InMemorySettlementEvidenceRegister();
            var moduleB = new InMemorySettlementEvidenceRegister();

            var accepted = await moduleA.RecordAsync(
                Fact("fact-facade-1", SettlementEvidenceClass.RailSettlement, paymentId: "pay-facade"),
                new PaymentIdentity("pay-facade", 750.00m, "USD"));
            Assert.True(accepted.Accepted);

            var projection = await moduleB.ProjectAsync("pay-facade");
            Assert.True(projection.RailSettled);
            Assert.True(projection.PartialOutcome);
            Assert.False(projection.BeneficiaryCredited);
        }
        finally
        {
            Environment.SetEnvironmentVariable("KORENET_PAYMENT_TRUTH_STORE_DIR", previous);
        }
    }

    // ---------- In-memory mode: explicit opt-in shared journal ----------

    [Fact]
    public async Task Journal_ExplicitSharedInstance_SharesFacts_SameProcess()
    {
        // SharedInMemory is the documented opt-in for single-process hosts;
        // the evidence-register resolver deliberately does NOT auto-wrap the
        // non-durable fallback (per-resolution isolation preserved).
        var journal = SettlementFactJournal.SharedInMemory;
        var a = new JournalSettlementEvidenceRegister(new MemorySettlementEvidenceRegister(), journal);
        var b = new JournalSettlementEvidenceRegister(new MemorySettlementEvidenceRegister(), journal);

        await a.RecordAsync(
            Fact("fact-mem-1", SettlementEvidenceClass.TransportAck, paymentId: "pay-mem"),
            new PaymentIdentity("pay-mem", 10.00m, "EUR"));

        var projection = await b.ProjectAsync("pay-mem");
        Assert.True(projection.TransportAcknowledged);
        Assert.False(projection.RailSettled);
    }
}
