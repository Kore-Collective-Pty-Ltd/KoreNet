using Common.Fabric.PaymentConfirmation.Models;
using Common.Fabric.PaymentConfirmation.Services;
using Xunit;

namespace Common.Fabric.Tests.PaymentConfirmation;

/// <summary>OmegaFinal — evidence-backed customer status.</summary>
public sealed class CustomerPaymentStatusProjectionTests
{
    private static readonly DateTimeOffset T0 = new(2026, 12, 13, 9, 0, 0, TimeSpan.Zero);
    private const string Account = "62000000001";
    private const string Trn = "TRN-0001";
    private const string Uetr = "4d36e96e-e325-4a2a-8d20-1f27a51bb951";

    private static readonly PaymentStatusSubject Subject = new(Trn, Uetr, Account, 250_000m, "ZAR");

    private static HashSet<string> Set(params string[] v) => new(v, StringComparer.Ordinal);

    private static readonly BankRailEvidenceContract IsoWithAvailability = new(
        "FIRNZAJJ", "iso20022",
        DeliveryTypes: Set("transport-ack", "pain.002"),
        AcceptanceTypes: Set("pain.002", "pacs.002"),
        PostingTypes: Set("camt.054"),
        AvailabilityTypes: Set("bank-api:funds-availability"),
        RejectionTypes: Set("pain.002", "pacs.002"),
        ReversalTypes: Set("pacs.004"));

    private static readonly BankRailEvidenceContract PostingOnly =
        IsoWithAvailability with { AvailabilityTypes = Set() };

    private static StatusEvidence Ev(
        string id, string type, StatusEvidenceSemantic semantic, int minutes = 0,
        StatusEvidenceOrigin origin = StatusEvidenceOrigin.Bank, bool authenticated = true,
        string? account = Account, decimal? amount = 250_000m, string? instructionRef = Trn) =>
        new(id, type, semantic, origin, authenticated, "FIRNZAJJ", instructionRef, Uetr, account, amount, "ZAR",
            T0.AddMinutes(minutes), $"raw://{id}");

    private static StatusEvidence Ack(int m = 0) => Ev("ack-1", "transport-ack", StatusEvidenceSemantic.TransportAcknowledgement, m, StatusEvidenceOrigin.Network);
    private static StatusEvidence Accept(int m = 1) => Ev("acc-1", "pain.002", StatusEvidenceSemantic.BankAcceptance, m);
    private static StatusEvidence Post(int m = 2, string id = "post-1") => Ev(id, "camt.054", StatusEvidenceSemantic.AccountPosting, m);

    [Fact]
    public void Bank_posting_confirmed_with_availability_unverified_shows_Posted_not_available()
    {
        var view = CustomerPaymentStatusProjection.Project(Subject, IsoWithAvailability, [Ack(), Accept(), Post()]);

        Assert.Equal(CustomerPaymentStatus.Posted, view.Status);
        Assert.True(view.PostingConfirmed);
        Assert.False(view.AvailabilityConfirmed);
        Assert.Equal("Posted to the beneficiary account. The bank has not yet confirmed the funds are available to spend.",
            view.CustomerMessage);
        Assert.Contains("funds availability not yet verified by the bank", view.OutstandingConditions);
    }

    [Fact]
    public void Availability_needs_bank_evidence_for_the_account_and_amount_net_of_holds()
    {
        var held = Ev("avl-held", "bank-api:funds-availability", StatusEvidenceSemantic.FundsAvailability, 3)
            with { AvailableAmount = 200_000m, HeldAmount = 50_000m };
        var partial = CustomerPaymentStatusProjection.Project(Subject, IsoWithAvailability, [Post(), held]);
        Assert.Equal(CustomerPaymentStatus.Posted, partial.Status);
        Assert.Contains(partial.Dispositions, d => d.EvidenceId == "avl-held" && d.Reason.Contains("50000 held"));

        var full = Ev("avl-full", "bank-api:funds-availability", StatusEvidenceSemantic.FundsAvailability, 4)
            with { AvailableAmount = 250_000m, HeldAmount = 0m };
        var available = CustomerPaymentStatusProjection.Project(Subject, IsoWithAvailability, [Post(), held, full]);
        Assert.Equal(CustomerPaymentStatus.AvailableToSpend, available.Status);
        Assert.True(available.AvailabilityConfirmed);
    }

    [Fact]
    public void Rail_that_cannot_attest_availability_retains_the_highest_evidenced_status()
    {
        var claimed = Ev("avl-x", "bank-api:funds-availability", StatusEvidenceSemantic.FundsAvailability, 3)
            with { AvailableAmount = 250_000m };

        var view = CustomerPaymentStatusProjection.Project(Subject, PostingOnly, [Post(), claimed]);

        Assert.Equal(CustomerPaymentStatus.Posted, view.Status);
        Assert.Equal("Posted to the beneficiary account. This bank does not report when funds become available to spend.",
            view.CustomerMessage);
    }

    [Fact]
    public void Generic_acknowledgement_and_undifferentiated_balance_never_establish_posting()
    {
        var ackLabelledPosting = Ev("ack-as-post", "transport-ack", StatusEvidenceSemantic.AccountPosting, 1);
        var balance = Ev("bal-1", "camt.052", StatusEvidenceSemantic.BalanceSnapshot, 2);

        var view = CustomerPaymentStatusProjection.Project(Subject, IsoWithAvailability, [Ack(), ackLabelledPosting, balance]);

        Assert.Equal(CustomerPaymentStatus.Delivered, view.Status);
        Assert.False(view.PostingConfirmed);
    }

    [Fact]
    public void Internal_records_keep_their_source_but_cannot_upgrade_bank_status()
    {
        var ull = Ev("ull-anchor-1", "ull-anchor", StatusEvidenceSemantic.AccountPosting, 3, StatusEvidenceOrigin.KoreNetInternal);
        var oracle = Ev("oracle-1", "oracle-broadcast", StatusEvidenceSemantic.FundsAvailability, 4, StatusEvidenceOrigin.KoreNetInternal);
        var pcf = Ev("pcf-1", "pcf-event", StatusEvidenceSemantic.AccountPosting, 5, StatusEvidenceOrigin.KoreNetInternal);

        var view = CustomerPaymentStatusProjection.Project(Subject, IsoWithAvailability, [Accept(), ull, oracle, pcf]);

        Assert.Equal(CustomerPaymentStatus.AcceptedByBank, view.Status);
        Assert.Equal(["raw://ull-anchor-1", "raw://oracle-1", "raw://pcf-1"], view.RetainedInternalEvidenceRefs);
    }

    [Fact]
    public void Duplicate_and_out_of_order_evidence_project_the_same_status()
    {
        var inOrder = CustomerPaymentStatusProjection.Project(Subject, IsoWithAvailability, [Ack(), Accept(), Post()]);
        var shuffled = CustomerPaymentStatusProjection.Project(Subject, IsoWithAvailability, [Post(), Post(), Ack(), Accept(), Ack()]);

        Assert.Equal(inOrder.Status, shuffled.Status);
        Assert.Equal(2, shuffled.Dispositions.Count(d => d.Reason.StartsWith("duplicate")));
    }

    [Fact]
    public void Mismatched_account_amount_or_transaction_evidence_is_refused()
    {
        var otherAccount = Post(id: "post-acct") with { AccountId = "99999999999" };
        var otherAmount = Post(id: "post-amt") with { Amount = 250_000.01m };
        var otherTrn = Post(id: "post-trn") with { InstructionRef = "TRN-9999" };
        var unauthenticated = Post(id: "post-unauth") with { Authenticated = false };

        var view = CustomerPaymentStatusProjection.Project(
            Subject, IsoWithAvailability, [Accept(), otherAccount, otherAmount, otherTrn, unauthenticated]);

        Assert.Equal(CustomerPaymentStatus.AcceptedByBank, view.Status);
        Assert.Contains(view.Dispositions, d => d.EvidenceId == "post-acct" && d.Reason == "evidence is for a different account");
        Assert.Contains(view.Dispositions, d => d.EvidenceId == "post-amt" && d.Reason.Contains("amount"));
        Assert.Contains(view.Dispositions, d => d.EvidenceId == "post-trn" && d.Reason.Contains("different transaction"));
        Assert.Contains(view.Dispositions, d => d.EvidenceId == "post-unauth" && d.Reason == "evidence not authenticated");
    }

    [Fact]
    public void Contradictory_evidence_puts_the_payment_under_review()
    {
        var rejection = Ev("rjct-1", "pacs.002", StatusEvidenceSemantic.Rejection, 3);

        var view = CustomerPaymentStatusProjection.Project(Subject, IsoWithAvailability, [Accept(), Post(), rejection]);

        Assert.Equal(CustomerPaymentStatus.UnderReview, view.Status);
        Assert.False(view.PostingConfirmed);
    }

    [Fact]
    public void Legitimate_reversal_and_bank_correction_are_preserved()
    {
        var reversal = Ev("ret-1", "pacs.004", StatusEvidenceSemantic.Reversal, 10);
        var returned = CustomerPaymentStatusProjection.Project(Subject, IsoWithAvailability, [Accept(), Post(), reversal]);
        Assert.Equal(CustomerPaymentStatus.Returned, returned.Status);

        var mistaken = Ev("rjct-err", "pacs.002", StatusEvidenceSemantic.Rejection, 3);
        var correction = Ev("acc-corr", "pacs.002", StatusEvidenceSemantic.BankAcceptance, 4) with { SupersedesEvidenceId = "rjct-err" };
        var corrected = CustomerPaymentStatusProjection.Project(Subject, IsoWithAvailability, [mistaken, correction, Post()]);
        Assert.Equal(CustomerPaymentStatus.Posted, corrected.Status);
        Assert.Contains(corrected.Dispositions, d => d.EvidenceId == "rjct-err" && d.Reason == "superseded by bank correction acc-corr");
    }

    [Fact]
    public void Historical_record_without_evidence_keeps_its_legacy_status_unverified()
    {
        var legacy = Subject with { LegacyStatus = "COMPLETED" };

        var view = CustomerPaymentStatusProjection.Project(legacy, IsoWithAvailability, []);

        Assert.Equal(CustomerPaymentStatus.AwaitingBankEvidence, view.Status);
        Assert.Equal("COMPLETED", view.LegacyStatusUnverified);
        Assert.False(view.PostingConfirmed);
    }
}
