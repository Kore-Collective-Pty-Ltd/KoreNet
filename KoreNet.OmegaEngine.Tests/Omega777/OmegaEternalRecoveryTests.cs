using FluentAssertions;
using KoreNet.OmegaEngine.Omega777;
using Xunit;
using static KoreNet.OmegaEngine.Tests.Omega777.Omega777Harness;

namespace KoreNet.OmegaEngine.Tests.Omega777;

/// <summary>OmegaEternal — recovery without duplicate payment.</summary>
public sealed class OmegaEternalRecoveryTests
{
    private sealed class ExecutorCrashed : Exception;

    /// <summary>Simulates the executor process dying while persisting the bank's response.</summary>
    private sealed class CrashBeforeResponsePersisted(IInstructionJournal inner) : IInstructionJournal
    {
        public Task<InstructionJournalEntry> BeginAsync(OutboundInstruction i, DateTimeOffset now, CancellationToken ct = default) => inner.BeginAsync(i, now, ct);
        public Task<InstructionJournalEntry?> GetAsync(string id, CancellationToken ct = default) => inner.GetAsync(id, ct);
        public Task<IReadOnlyList<InstructionJournalEntry>> ListByStateAsync(InstructionState s, CancellationToken ct = default) => inner.ListByStateAsync(s, ct);

        public Task<bool> TryReplaceAsync(InstructionJournalEntry expected, InstructionJournalEntry next, CancellationToken ct = default) =>
            next.State == InstructionState.Transmitted ? throw new ExecutorCrashed() : inner.TryReplaceAsync(expected, next, ct);
    }

    private sealed class UnavailableEnquiry : IBankStatusEnquiry
    {
        public int Calls;
        public Task<BankStatusEnquiryResult> EnquireAsync(InstructionJournalEntry entry, CancellationToken ct = default)
        {
            Calls++;
            return Task.FromResult(new BankStatusEnquiryResult(BankStatusEnquiryOutcome.Unavailable, null, false, "enquiry-timeout"));
        }
    }

    private static RtnEvidence Posting(string evidenceId, string bankRef = "BANKREF-TRN-0001") =>
        new(evidenceId, "TRN-0001", bankRef, RtnOutcome.Posted, true, "FIRNZAJJ",
            new DateTimeOffset(2026, 12, 13, 9, 0, 0, TimeSpan.Zero), "camt054-0001", 250_000m, "ZAR");

    [Fact]
    public async Task Interrupted_executor_recovers_with_one_transmission_one_posting_and_a_full_trace()
    {
        var h = new Omega777Harness();
        await h.ActivateBothRoutesAsync();
        var bank = new RecordingBank();
        var ull = new RecordingUll();

        var firstRun = h.Dispatcher(new CrashBeforeResponsePersisted(h.Journal));
        var crash = () => firstRun.DispatchAsync(Instruction(), bank);
        await crash.Should().ThrowAsync<ExecutorCrashed>();
        bank.AcceptedByBank.Should().ContainKey("TRN-0001", "the bank accepted before KoreNet recorded the response");
        (await h.Journal.GetAsync("TRN-0001"))!.State.Should().Be(InstructionState.Dispatching);

        var restarted = h.Dispatcher();
        var recovered = await restarted.RecoverAsync();
        recovered.Single().Outcome.Should().Be(DispatchOutcome.PendingReconciliation);
        (await restarted.DispatchAsync(Instruction(path: ExecutionPath.Recovery), bank)).Outcome
            .Should().Be(DispatchOutcome.AlreadyHandled, "an ambiguous instruction is never resent");

        var ingestor = new RtnEvidenceIngestor(h.Journal, ull, h.Clock);
        var first = await ingestor.IngestAsync(Posting("rtn-delayed-0001"));
        var second = await ingestor.IngestAsync(Posting("rtn-delayed-0001"));

        first.Outcome.Should().Be(RtnIngestOutcome.Applied);
        second.Outcome.Should().Be(RtnIngestOutcome.Duplicate);
        bank.Calls.Should().Be(1);
        ull.Postings.Should().Be(1);
        var trace = InstructionTrace.From((await h.Journal.GetAsync("TRN-0001"))!);
        trace.Should().BeEquivalentTo(new InstructionTrace(
            "TRN-0001", "BANKREF-TRN-0001", "ULL-TRN-0001", InstructionState.Reconciled, ["rtn-delayed-0001"]));
    }

    [Fact]
    public async Task Recovery_without_bank_evidence_keeps_the_instruction_pending_and_visible()
    {
        var h = new Omega777Harness();
        await h.ActivateBothRoutesAsync();
        var bank = new RecordingBank();
        var enquiry = new UnavailableEnquiry();
        var profiles = new RailRecoveryProfiles([new RailRecoveryProfile(Rail, SafeReplay: false, SupportsStatusEnquiry: true)]);

        await h.Dispatcher(new CrashBeforeResponsePersisted(h.Journal)).Invoking(d => d.DispatchAsync(Instruction(), bank))
            .Should().ThrowAsync<ExecutorCrashed>();

        var restarted = h.Dispatcher(profiles: profiles, enquiry: enquiry);
        (await restarted.RecoverAsync()).Single().Outcome.Should().Be(DispatchOutcome.PendingReconciliation);
        (await restarted.RecoverAsync()).Single().Outcome.Should().Be(DispatchOutcome.PendingReconciliation);
        var retry = await restarted.RetryAsync("TRN-0001", bank);

        retry.Outcome.Should().Be(DispatchOutcome.AlreadyHandled);
        bank.Calls.Should().Be(1);
        enquiry.Calls.Should().Be(2);
        var queue = await restarted.PendingReconciliationAsync();
        queue.Single().InstructionId.Should().Be("TRN-0001");
        queue.Single().Note.Should().Contain("bank outcome unknown");
    }

    [Fact]
    public async Task Authenticated_status_enquiry_confirms_acceptance_without_retransmission()
    {
        var h = new Omega777Harness();
        await h.ActivateBothRoutesAsync();
        var bank = new RecordingBank { Behaviour = _ => BankTransmissionResult.Unknown("socket reset") };
        var enquiry = new AcceptedEnquiry();
        var profiles = new RailRecoveryProfiles([new RailRecoveryProfile(Rail, false, true)]);
        var dispatcher = h.Dispatcher(profiles: profiles, enquiry: enquiry);

        await dispatcher.DispatchAsync(Instruction(), bank);
        var resolved = (await dispatcher.RecoverAsync()).Single();

        resolved.Outcome.Should().Be(DispatchOutcome.Transmitted);
        resolved.Entry.BankReference.Should().Be("BANKREF-ENQ");
        bank.Calls.Should().Be(1);
    }

    [Fact]
    public async Task Evidence_with_a_different_bank_reference_or_unauthenticated_evidence_is_not_applied()
    {
        var h = new Omega777Harness();
        await h.ActivateBothRoutesAsync();
        await h.Dispatcher().DispatchAsync(Instruction(), new RecordingBank());
        var ull = new RecordingUll();
        var ingestor = new RtnEvidenceIngestor(h.Journal, ull, h.Clock);

        (await ingestor.IngestAsync(Posting("rtn-x", bankRef: "OTHER-BANK-REF"))).Outcome.Should().Be(RtnIngestOutcome.Mismatch);
        (await ingestor.IngestAsync(Posting("rtn-y") with { Authenticated = false })).Outcome.Should().Be(RtnIngestOutcome.Unauthenticated);
        (await ingestor.IngestAsync(Posting("rtn-z") with { InstructionId = "TRN-UNKNOWN" })).Outcome.Should().Be(RtnIngestOutcome.Unmatched);
        ull.Postings.Should().Be(0);
    }

    private sealed class AcceptedEnquiry : IBankStatusEnquiry
    {
        public Task<BankStatusEnquiryResult> EnquireAsync(InstructionJournalEntry entry, CancellationToken ct = default) =>
            Task.FromResult(new BankStatusEnquiryResult(BankStatusEnquiryOutcome.Accepted, "BANKREF-ENQ", true, "pain002-enq-1"));
    }
}
