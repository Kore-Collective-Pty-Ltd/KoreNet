using Common.Fabric.Finality;
using Common.Fabric.Finality.NostroFfc;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace Common.Fabric.Tests.Finality;

public class NostroFfcFinalityTests
{
    private static readonly DateTimeOffset Now = new(2026, 12, 7, 10, 0, 0, TimeSpan.Zero);
    private static readonly FinalityRouteRules Rules = new("NOSTRO-FFC", "1.0.0", RequiresDltCommit: false);
    private static readonly FinalityTraceKey Trace = new("KNP-1", "corr-1", "uetr-1");

    private static CoreLedgerInstruction Instruction() =>
        new("INS-1", "hash-1", 1000m, "USD", "BEN-ACC", "FFC-REF", "PAIR-1");
    private static BookingAEvidence BookingA(decimal amount = 1000m, bool reconciled = true, bool authenticated = true) =>
        new("BA-1", "NOSTRO-USD", amount, "USD", new DateOnly(2026, 12, 7), "FFC-REF", true, reconciled, "CORR-BANK", authenticated);
    private static BookingBEvidence BookingB(string? linkedA = "BA-1", string account = "BEN-ACC") =>
        new("BB-1", account, 1000m, "USD", new DateOnly(2026, 12, 7), "FFC-REF", linkedA, true, "BEN-BANK", true);
    private static AvailabilityEvidence Available(bool hold = false) => new("AV-1", 1000m, "USD", hold, "BEN-BANK", true);

    private static NostroFfcEvidenceBundle Bundle(
        BookingAEvidence? a = null, BookingBEvidence? b = null, AvailabilityEvidence? av = null,
        ReconciliationEvidence? rec = null, DltCommitProof? dlt = null,
        IReadOnlyList<InstitutionalReturnEvidence>? returns = null, FinalityTraceKey? trace = null,
        bool dispatched = true) =>
        new(trace ?? Trace, Instruction(),
            dispatched ? new TransportDispatchEvidence("TRN-1", "proxy", Now, "corr-1") : null,
            returns ?? Array.Empty<InstitutionalReturnEvidence>(), a, b, av, dlt, rec);

    private static ReconciliationEvidence Reconciled(params string[] conflicts) => new("LT-1", true, conflicts);

    [Fact]
    public void BookingAOnly_IsNostroFundedFfcPending_WithSentinelCase()
    {
        var d = LedgerFinalityRules.Evaluate(Bundle(a: BookingA()), Rules, Now);
        Assert.Equal(OperatorFinalityStatus.NostroFundedFfcPending, d.Status);
        Assert.Equal("Nostro funded · FFC pending", d.OperatorLabel);
        Assert.Equal(LedgerFinalityDecisionKind.PARTIAL, d.Decision);
        Assert.Equal(SentinelFinalityCaseReasons.BookingBMissing, d.SentinelCaseReason);
        Assert.Contains(d.Missing, m => m.StartsWith("Booking B"));
    }

    [Fact]
    public void FullChain_IsFinal_WithoutSentinelCase()
    {
        var d = LedgerFinalityRules.Evaluate(Bundle(BookingA(), BookingB(), Available(), Reconciled()), Rules, Now);
        Assert.Equal(OperatorFinalityStatus.PaymentFinalityVerified, d.Status);
        Assert.Equal(LedgerFinalityDecisionKind.FINAL, d.Decision);
        Assert.Null(d.SentinelCaseReason);
        Assert.Contains("booking-a:CORR-BANK:BA-1", d.EvidenceReferences);
        Assert.Contains("booking-b:BEN-BANK:BB-1", d.EvidenceReferences);
    }

    [Fact]
    public void BookingBWithoutBookingA_IsNotBeneficiaryPosted()
    {
        var d = LedgerFinalityRules.Evaluate(Bundle(b: BookingB(linkedA: null)), Rules, Now);
        Assert.Equal(OperatorFinalityStatus.Dispatched, d.Status);
        Assert.Equal(SentinelFinalityCaseReasons.BookingBUnlinked, d.SentinelCaseReason);
    }

    [Fact]
    public void UnreconciledOrUnauthenticatedBookingA_DoesNotProveNostroFunding()
    {
        Assert.Equal(OperatorFinalityStatus.Dispatched,
            LedgerFinalityRules.Evaluate(Bundle(a: BookingA(reconciled: false)), Rules, Now).Status);
        Assert.Equal(OperatorFinalityStatus.Dispatched,
            LedgerFinalityRules.Evaluate(Bundle(a: BookingA(authenticated: false)), Rules, Now).Status);
    }

    [Fact]
    public void BookingAWithoutDispatch_IsNotProved()
    {
        var d = LedgerFinalityRules.Evaluate(Bundle(a: BookingA(), dispatched: false), Rules, Now);
        Assert.Equal(OperatorFinalityStatus.NoEvidence, d.Status);
        Assert.Equal(LedgerFinalityDecisionKind.UNKNOWN, d.Decision);
    }

    [Theory]
    [InlineData("amount")]
    [InlineData("account")]
    [InlineData("link")]
    [InlineData("recon")]
    public void Contradictions_AreExceptions_AndBlockFinality(string kind)
    {
        var bundle = kind switch
        {
            "amount" => Bundle(BookingA(amount: 999m), BookingB(), Available(), Reconciled()),
            "account" => Bundle(BookingA(), BookingB(account: "OTHER"), Available(), Reconciled()),
            "link" => Bundle(BookingA(), BookingB(linkedA: "BA-OTHER"), Available(), Reconciled()),
            _ => Bundle(BookingA(), BookingB(), Available(), Reconciled("charge differs")),
        };
        var d = LedgerFinalityRules.Evaluate(bundle, Rules, Now);
        Assert.Equal(LedgerFinalityDecisionKind.EXCEPTION, d.Decision);
        Assert.NotEqual(OperatorFinalityStatus.PaymentFinalityVerified, d.Status);
        Assert.Equal(SentinelFinalityCaseReasons.LedgerTruthConflict, d.SentinelCaseReason);
        Assert.NotEmpty(d.Contradictions);
    }

    [Fact]
    public void Hold_StopsAtBeneficiaryPosted()
    {
        var d = LedgerFinalityRules.Evaluate(Bundle(BookingA(), BookingB(), Available(hold: true), Reconciled()), Rules, Now);
        Assert.Equal(OperatorFinalityStatus.BeneficiaryPosted, d.Status);
        Assert.Equal(LedgerFinalityDecisionKind.PARTIAL, d.Decision);
    }

    [Fact]
    public void RequiredDltCommitMissing_IsAHardGap()
    {
        var rules = Rules with { RequiresDltCommit = true };
        var d = LedgerFinalityRules.Evaluate(Bundle(BookingA(), BookingB(), Available(), Reconciled()), rules, Now);
        Assert.Equal(OperatorFinalityStatus.FundsAvailable, d.Status);
        Assert.Equal(SentinelFinalityCaseReasons.DltCommitMissing, d.SentinelCaseReason);

        var withProof = LedgerFinalityRules.Evaluate(
            Bundle(BookingA(), BookingB(), Available(), Reconciled(), new DltCommitProof("0xabc", "korechain-1", "1234", "digest")),
            rules, Now);
        Assert.Equal(LedgerFinalityDecisionKind.FINAL, withProof.Decision);
    }

    [Fact]
    public void AuthenticatedAcknowledgement_IsReceivedByBank_UnauthenticatedIsIgnored()
    {
        var ack = new InstitutionalReturnEvidence("BANK-REF", "EXEC-BANK", "ACCP", InstitutionalReturnKind.Acknowledgement, true, "uetr-1", Now);
        Assert.Equal(OperatorFinalityStatus.ReceivedByBank,
            LedgerFinalityRules.Evaluate(Bundle(returns: new[] { ack }), Rules, Now).Status);
        Assert.Equal(OperatorFinalityStatus.Dispatched,
            LedgerFinalityRules.Evaluate(Bundle(returns: new[] { ack with { Authenticated = false } }), Rules, Now).Status);
    }

    [Fact]
    public void Return_IsTerminalException()
    {
        var ret = new InstitutionalReturnEvidence("RET-1", "EXEC-BANK", "RJCT AC04", InstitutionalReturnKind.Rejection, true, "corr-1", Now);
        var d = LedgerFinalityRules.Evaluate(Bundle(returns: new[] { ret }), Rules, Now);
        Assert.Equal(OperatorFinalityStatus.RejectedOrReturned, d.Status);
        Assert.Equal(SentinelFinalityCaseReasons.RejectedOrReturned, d.SentinelCaseReason);

        var afterBooking = LedgerFinalityRules.Evaluate(Bundle(a: BookingA(), returns: new[] { ret }), Rules, Now);
        Assert.Equal(SentinelFinalityCaseReasons.LedgerTruthConflict, afterBooking.SentinelCaseReason);
    }

    [Fact]
    public void InvalidTrace_IsUnknown()
    {
        var d = LedgerFinalityRules.Evaluate(Bundle(a: BookingA(), trace: new FinalityTraceKey("KNP-1", null, null)), Rules, Now);
        Assert.Equal(LedgerFinalityDecisionKind.UNKNOWN, d.Decision);
        Assert.Empty(d.EvidenceReferences);
    }

    [Fact]
    public void DecisionHash_IsDeterministic()
    {
        var a = LedgerFinalityRules.Evaluate(Bundle(a: BookingA()), Rules, Now);
        var b = LedgerFinalityRules.Evaluate(Bundle(a: BookingA()), Rules, Now.AddMinutes(5));
        Assert.Equal(a.DecisionHash, b.DecisionHash);
    }

    private sealed class FixedQuery(InstructionQueryOutcome outcome, bool throws = false) : IPaymentInstructionStatusQuery
    {
        public int Calls { get; private set; }
        public Task<InstructionStatusQueryResult> QueryAsync(FinalityTraceKey trace, CancellationToken ct = default)
        {
            Calls++;
            if (throws) throw new HttpRequestException("down");
            return Task.FromResult(new InstructionStatusQueryResult(outcome, "test", null));
        }
    }

    private static Task<RetryDecision> Retry(InstructionQueryOutcome outcome, LedgerFinalityDecision d, bool throws = false) =>
        new QueryBeforeRetryGuard(new FixedQuery(outcome, throws), NullLogger<QueryBeforeRetryGuard>.Instance).EvaluateAsync(d);

    [Fact]
    public async Task QueryBeforeRetry_DeniesUnlessAuthoritativelyRejectedWithoutBooking()
    {
        var ffcPending = LedgerFinalityRules.Evaluate(Bundle(a: BookingA()), Rules, Now);
        var dispatched = LedgerFinalityRules.Evaluate(Bundle(), Rules, Now);
        var ret = new InstitutionalReturnEvidence("RET-1", "EXEC-BANK", "RJCT", InstitutionalReturnKind.Return, true, "corr-1", Now);
        var returned = LedgerFinalityRules.Evaluate(Bundle(returns: new[] { ret }), Rules, Now);
        var returnedAfterBooking = LedgerFinalityRules.Evaluate(Bundle(a: BookingA(), returns: new[] { ret }), Rules, Now);

        Assert.False((await Retry(InstructionQueryOutcome.RejectedOrReturned, ffcPending)).RetryConsiderable);
        Assert.False((await Retry(InstructionQueryOutcome.Unavailable, returned)).RetryConsiderable);
        Assert.False((await Retry(InstructionQueryOutcome.InFlight, returned)).RetryConsiderable);
        Assert.False((await Retry(InstructionQueryOutcome.RejectedOrReturned, returned, throws: true)).RetryConsiderable);
        Assert.False((await Retry(InstructionQueryOutcome.RejectedOrReturned, dispatched)).RetryConsiderable);
        Assert.False((await Retry(InstructionQueryOutcome.RejectedOrReturned, returnedAfterBooking)).RetryConsiderable);
        Assert.True((await Retry(InstructionQueryOutcome.RejectedOrReturned, returned)).RetryConsiderable);
    }

    [Fact]
    public async Task QueryBeforeRetry_AlwaysQueriesFirst()
    {
        var q = new FixedQuery(InstructionQueryOutcome.InFlight);
        var guard = new QueryBeforeRetryGuard(q, NullLogger<QueryBeforeRetryGuard>.Instance);
        await guard.EvaluateAsync(LedgerFinalityRules.Evaluate(Bundle(a: BookingA()), Rules, Now));
        Assert.Equal(1, q.Calls);
    }

    [Fact]
    public async Task PcfQuery_UnavailableVectorIsUnavailable()
    {
        var q = new PcfInstructionStatusQuery(new NullPcf());
        Assert.Equal(InstructionQueryOutcome.Unavailable, (await q.QueryAsync(Trace)).Outcome);
    }

    private sealed class NullPcf : IPaymentFinalityVectorClient
    {
        public Task<PaymentFinalityLookup> GetAsync(string paymentId, CancellationToken cancellationToken = default) =>
            Task.FromResult(PaymentFinalityLookup.Failed("PCF unreachable"));
    }

    private sealed class Sinks(bool accept) : ISentinelFinalityCaseSink, IUllFinalityOutcomeWriter
    {
        public List<SentinelFinalityCase> Cases { get; } = new();
        public List<LedgerFinalityDecision> Outcomes { get; } = new();
        public Task<bool> OpenAsync(SentinelFinalityCase c, CancellationToken ct = default) { Cases.Add(c); return Task.FromResult(accept); }
        public Task<bool> RecordAsync(LedgerFinalityDecision d, CancellationToken ct = default) { Outcomes.Add(d); return Task.FromResult(accept); }
    }

    [Fact]
    public async Task Mesh_OpensSentinelCaseForFfcPendingAndRecordsUllOutcome()
    {
        var sinks = new Sinks(accept: true);
        var mesh = new LedgerFinalityMesh(sinks, sinks, NullLogger<LedgerFinalityMesh>.Instance);
        var pub = await mesh.DecideAndRecordAsync(Bundle(a: BookingA()), Rules);
        Assert.True(pub.SentinelCaseOpened);
        Assert.True(pub.UllRecorded);
        var c = Assert.Single(sinks.Cases);
        Assert.Equal("KNP-1:BOOKING_B_MISSING", c.CaseKey);
        Assert.Equal(LedgerFinalityMesh.QueryBeforeRetryAction, c.RequiredAction);
        Assert.Equal("Nostro funded · FFC pending", Assert.Single(sinks.Outcomes).OperatorLabel);
    }

    [Fact]
    public async Task Mesh_FinalOpensNoCase_AndReportsBrokerRefusal()
    {
        var sinks = new Sinks(accept: false);
        var mesh = new LedgerFinalityMesh(sinks, sinks, NullLogger<LedgerFinalityMesh>.Instance);
        var pub = await mesh.DecideAndRecordAsync(Bundle(BookingA(), BookingB(), Available(), Reconciled()), Rules);
        Assert.Null(pub.SentinelCase);
        Assert.Empty(sinks.Cases);
        Assert.False(pub.UllRecorded);
    }
}
