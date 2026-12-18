using FluentAssertions;
using KoreNet.OmegaEngine.Omega777;
using Xunit;
using static KoreNet.OmegaEngine.Tests.Omega777.Omega777Harness;

namespace KoreNet.OmegaEngine.Tests.Omega777;

/// <summary>OmegaSovereign — institutional mandate enforced at the final outbound boundary.</summary>
public sealed class OmegaSovereignMandateTests
{
    private sealed class NotReceivedEnquiry : IBankStatusEnquiry
    {
        public Task<BankStatusEnquiryResult> EnquireAsync(InstructionJournalEntry entry, CancellationToken ct = default) =>
            Task.FromResult(new BankStatusEnquiryResult(BankStatusEnquiryOutcome.NotReceived, null, true, "pacs028-enquiry-001"));
    }

    [Fact]
    public async Task Entitled_operator_with_release_GO_cannot_transmit_an_out_of_mandate_instruction()
    {
        var h = new Omega777Harness();
        await h.ActivateBothRoutesAsync();
        var bank = new RecordingBank();

        var result = await h.Dispatcher().DispatchAsync(
            Instruction(currency: "USD", path: ExecutionPath.Operator), bank);

        result.Outcome.Should().Be(DispatchOutcome.Blocked);
        bank.Calls.Should().Be(0);
        var audit = h.Audit.Records.Last(r => r.InstructionId == "TRN-0001");
        audit.Allowed.Should().BeFalse();
        audit.Control.Should().Be(Omega777Controls.SovereignMandate);
        audit.Reason.Should().Contain("currency USD not authorised");
        audit.ErrorTopic.Should().Be("korenet-payment-errors");
        var decision = h.Decision([RouteA, RouteB]);
        var serialised = string.Join('|', h.Audit.Records.Select(r => r.ToString()));
        serialised.Should().NotContain(decision.OwnerAuthorisation!.Signature)
            .And.NotContain(decision.IndependentApprovals[0].Signature);
    }

    [Fact]
    public async Task Revoked_mandate_blocks_the_retry_path()
    {
        var h = new Omega777Harness();
        await h.ActivateBothRoutesAsync();
        var bank = new RecordingBank { Behaviour = _ => BankTransmissionResult.Unknown("gateway timeout") };
        var profiles = new RailRecoveryProfiles([new RailRecoveryProfile(Rail, SafeReplay: false, SupportsStatusEnquiry: true)]);
        var dispatcher = h.Dispatcher(profiles: profiles, enquiry: new NotReceivedEnquiry());

        (await dispatcher.DispatchAsync(Instruction(), bank)).Outcome.Should().Be(DispatchOutcome.PendingReconciliation);
        var pending = (await dispatcher.PendingReconciliationAsync()).Single();
        (await dispatcher.ResolveAsync(pending)).Outcome.Should().Be(DispatchOutcome.ReadyForRetry);

        h.Mandates.SetStatus("mandate-001", MandateStatus.Revoked);
        bank.Behaviour = null;
        var retry = await dispatcher.RetryAsync("TRN-0001", bank);

        retry.Outcome.Should().Be(DispatchOutcome.Blocked);
        retry.FailedControl!.Reason.Should().Contain("mandate revoked");
        bank.Calls.Should().Be(1, "only the original attempt reached the bank");
        h.Audit.Records.Last().Path.Should().Be(ExecutionPath.Retry);
    }

    [Theory]
    [InlineData(500_000.00, true)]
    [InlineData(500_000.01, false)]
    public async Task Amount_at_the_authorised_limit_is_allowed_and_above_it_is_refused(double amount, bool allowed)
    {
        var h = new Omega777Harness();
        h.Mandates.Put(DefaultMandate(perInstructionLimit: 500_000m));
        await h.ActivateBothRoutesAsync();
        var bank = new RecordingBank();

        var result = await h.Dispatcher().DispatchAsync(Instruction(amount: (decimal)amount), bank);

        result.Outcome.Should().Be(allowed ? DispatchOutcome.Transmitted : DispatchOutcome.Blocked);
        bank.Calls.Should().Be(allowed ? 1 : 0);
    }

    [Fact]
    public async Task Cumulative_limit_holds_under_concurrent_requests()
    {
        var h = new Omega777Harness();
        h.Mandates.Put(DefaultMandate(cumulative: 100m));
        await h.ActivateBothRoutesAsync();
        var gate = h.Gate();

        var results = await Task.WhenAll(Enumerable.Range(0, 24).Select(i =>
            Task.Run(() => gate.AuthorizeAsync(Instruction($"TRN-C{i:00}", amount: 30m)))));

        results.Count(r => r.Allowed).Should().Be(3);
        results.Where(r => !r.Allowed).Should().OnlyContain(r =>
            r.FailedControl!.Control == Omega777Controls.SovereignCumulativeLimit);
        (await h.Usage.UsedAsync("mandate-001")).Should().Be(90m);
    }

    [Fact]
    public async Task Retrying_the_same_instruction_does_not_consume_the_cumulative_limit_twice()
    {
        var h = new Omega777Harness();
        h.Mandates.Put(DefaultMandate(cumulative: 100m));
        await h.ActivateBothRoutesAsync();
        var gate = h.Gate();

        (await gate.AuthorizeAsync(Instruction("TRN-R", amount: 60m))).Allowed.Should().BeTrue();
        (await gate.AuthorizeAsync(Instruction("TRN-R", amount: 60m, path: ExecutionPath.Retry))).Allowed.Should().BeTrue();

        (await h.Usage.UsedAsync("mandate-001")).Should().Be(60m);
    }

    [Fact]
    public async Task Required_signers_must_be_distinct_and_eligible()
    {
        var h = new Omega777Harness();
        await h.ActivateBothRoutesAsync();
        var gate = h.Gate();

        var duplicate = await gate.AuthorizeAsync(Instruction(signers: ["signer:cfo", "signer:cfo"]));
        var ineligible = await gate.AuthorizeAsync(Instruction(signers: ["signer:cfo", "signer:intern"]));
        var unauthenticated = await gate.AuthorizeAsync(Instruction(institution: null));

        duplicate.FailedControl!.Reason.Should().Contain("required signers not met: 1 of 2");
        ineligible.FailedControl!.Reason.Should().Contain("required signers not met: 1 of 2");
        unauthenticated.FailedControl!.Reason.Should().Be("institution not authenticated");
    }

    [Fact]
    public async Task Expired_mandate_is_refused()
    {
        var h = new Omega777Harness();
        await h.ActivateBothRoutesAsync();
        h.Mandates.Put(DefaultMandate() with { ValidToUtc = h.Clock.Now.AddSeconds(-1) });

        var result = await h.Gate().AuthorizeAsync(Instruction());

        result.FailedControl!.Reason.Should().Contain("outside its validity period");
    }
}
