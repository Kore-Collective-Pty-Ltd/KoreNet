using Common.Fabric.Audit;
using Common.Fabric.Logging;
using FluentAssertions;
using KorePaymentMirror.Module.Config;
using KorePaymentMirror.Module.Events;
using KorePaymentMirror.Module.Models;
using KorePaymentMirror.Module.Services;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Moq;
using Xunit;

namespace KorePaymentMirror.Module.Tests.Unit;

/// <summary>
/// Regression tests for the v1.1 follow-up fixes:
///   1. MintForPaymentAsync aborts (returns failure) when KMA resolution throws,
///      instead of proceeding to mint to a derived fallback address.
///   2. PauseTrancheAsync rejects pause requests for tranches that are already
///      None / Closed / Paused, before invoking the on-chain client. Without this
///      guard the on-chain pauseTranche reverts but the chain client's CallAsync path
///      can return a synthesised tx hash, leaving the off-chain repository flipped to
///      Paused while the chain stays Closed (silent ledger divergence).
/// </summary>
public class KorePaymentMirrorServiceTests
{
    private readonly Mock<IKmaResolverClient> _kma = new();
    private readonly Mock<IKorePaymentMirrorChainClient> _chain = new();
    private readonly Mock<ICryptoHostVenueRouter> _venue = new();
    private readonly Mock<IBenjiipProceedsSweeper> _benjiip = new();
    private readonly Mock<IFlashLoanClient> _flashLoan = new();
    private readonly Mock<IFlashMintClient> _flashMint = new();
    private readonly Mock<ICitibankInfinityCreditClient> _infinity = new();
    private readonly Mock<IMasterWalletReceiptClient> _receipt = new();
    private readonly Mock<ITrancheRepository> _repo = new();
    private readonly Mock<IAuditTrail> _audit = new();
    private readonly Mock<IStructuredLogger> _structured = new();
    private readonly Mock<IPaymentMirrorEventPublisher> _events = new();

    private KorePaymentMirrorService BuildService(KorePaymentMirrorOptions? overrides = null)
    {
        var options = overrides ?? new KorePaymentMirrorOptions
        {
            KoreStableAddress = "0x1111111111111111111111111111111111111111",
            MasterWalletReceiptAddress = string.Empty,
            // Default test fixture: every rail is permitted so legacy tests keep passing.
            // Egress / rail-toggle guards are exercised explicitly in their own tests by
            // overriding this options instance.
            RailToggleDefault = true
        };
        return new KorePaymentMirrorService(
            Mock.Of<ILogger<KorePaymentMirrorService>>(),
            _audit.Object,
            _structured.Object,
            _kma.Object,
            _chain.Object,
            _venue.Object,
            _benjiip.Object,
            _flashLoan.Object,
            _flashMint.Object,
            _infinity.Object,
            _receipt.Object,
            _repo.Object,
            _events.Object,
            Options.Create(options));
    }

    private static MirrorMintRequest SampleMint(
        string uetr = "uetr-1",
        string railName = "TEST_RAIL",
        EgressOutcome outcome = EgressOutcome.Dispatched) => new(
        Uetr: uetr,
        CustomerKoreId: "kore-id-1",
        DestinationBankAccount: "ZA-FNB-1234567890",
        Asset: "KORESTABLE",
        Amount: 100m,
        Currency: "USD",
        RailRef: "rail-ref-1",
        LickSignature: "lick-sig-1",
        RailName: railName,
        EgressOutcome: outcome);

    private static Tranche SampleTranche(string uetr, TrancheStatus status) => new(
        Uetr: uetr,
        CustomerKoreId: "kore-id-1",
        Asset: "0x1111111111111111111111111111111111111111",
        Recipient: "0xaaaa000000000000000000000000000000000001",
        DestinationVault: string.Empty,
        MintedAmount: 100m,
        Outstanding: 100m,
        FiatRedeemed: 0m,
        ProceedsCaptured: 0m,
        MintedAt: DateTimeOffset.UtcNow,
        SettledAt: null,
        Status: status,
        RailRef: "rail-ref-1",
        TxHashMint: "0xmint",
        TxHashSettle: null,
        TxHashRedeem: null,
        TxHashProceeds: null,
        ReceiptNftTokenId: null);

    [Fact]
    public async Task MintForPaymentAsync_OnKmaResolutionException_AbortsAndDoesNotCallChain()
    {
        _repo.Setup(r => r.GetAsync("uetr-1", It.IsAny<CancellationToken>())).ReturnsAsync((Tranche?)null);
        _kma.Setup(k => k.ResolveMirrorRecipientAsync("kore-id-1", "ZA-FNB-1234567890", It.IsAny<CancellationToken>()))
            .ThrowsAsync(new KmaResolutionException("kore-id-1", "ZA-FNB-1234567890", "KMA resolver unreachable"));

        var svc = BuildService();
        var result = await svc.MintForPaymentAsync(SampleMint());

        result.Success.Should().BeFalse();
        result.Operation.Should().Be("mint");
        result.TransactionHash.Should().BeNull();
        result.ErrorMessage.Should().Contain("KMA resolution failed");

        _chain.Verify(c => c.MintForPaymentAsync(
            It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(), It.IsAny<decimal>(),
            It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()),
            Times.Never, "must not mint to any fallback address when KMA resolution fails");
        _repo.Verify(r => r.UpsertAsync(It.IsAny<Tranche>(), It.IsAny<CancellationToken>()), Times.Never);
        _audit.Verify(a => a.LogAsync("KorePaymentMirror.MintAborted.KmaResolutionFailed", It.IsAny<object>()), Times.Once);
    }

    [Fact]
    public async Task MintForPaymentAsync_OnDuplicateUetr_ReturnsFailureWithoutCallingKma()
    {
        var existing = SampleTranche("uetr-1", TrancheStatus.Active);
        _repo.Setup(r => r.GetAsync("uetr-1", It.IsAny<CancellationToken>())).ReturnsAsync(existing);

        var svc = BuildService();
        var result = await svc.MintForPaymentAsync(SampleMint());

        result.Success.Should().BeFalse();
        result.ErrorMessage.Should().Contain("already exists");
        _kma.Verify(k => k.ResolveMirrorRecipientAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Theory]
    [InlineData(TrancheStatus.None)]
    [InlineData(TrancheStatus.Closed)]
    [InlineData(TrancheStatus.Paused)]
    public async Task PauseTrancheAsync_WhenStatusIsTerminalOrAlreadyPaused_RejectsAndDoesNotCallChain(TrancheStatus status)
    {
        var tranche = SampleTranche("uetr-1", status);
        _repo.Setup(r => r.GetAsync("uetr-1", It.IsAny<CancellationToken>())).ReturnsAsync(tranche);

        var svc = BuildService();
        var result = await svc.PauseTrancheAsync("uetr-1", "sentinel-flag", "lick-sig-1");

        result.Success.Should().BeFalse();
        result.Operation.Should().Be("pause");
        result.TransactionHash.Should().BeNull();
        result.ErrorMessage.Should().Contain(status.ToString());

        _chain.Verify(c => c.PauseTrancheAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()),
            Times.Never, "must not call on-chain pauseTranche when off-chain status would diverge from the chain's revert");
        _repo.Verify(r => r.UpsertAsync(It.Is<Tranche>(t => t.Status == TrancheStatus.Paused), It.IsAny<CancellationToken>()),
            Times.Never, "must not flip repository to Paused when on-chain pauseTranche would revert");
        _audit.Verify(a => a.LogAsync("KorePaymentMirror.PauseRejected", It.IsAny<object>()), Times.Once);
    }

    [Theory]
    [InlineData(TrancheStatus.Active)]
    [InlineData(TrancheStatus.Settled)]
    [InlineData(TrancheStatus.Redeemed)]
    public async Task PauseTrancheAsync_WhenStatusIsOperational_PausesAndCallsChain(TrancheStatus status)
    {
        var tranche = SampleTranche("uetr-1", status);
        _repo.Setup(r => r.GetAsync("uetr-1", It.IsAny<CancellationToken>())).ReturnsAsync(tranche);
        _chain.Setup(c => c.PauseTrancheAsync("uetr-1", "sentinel-flag", It.IsAny<CancellationToken>()))
            .ReturnsAsync("0xpause");

        var svc = BuildService();
        var result = await svc.PauseTrancheAsync("uetr-1", "sentinel-flag", "lick-sig-1");

        result.Success.Should().BeTrue();
        result.TransactionHash.Should().Be("0xpause");
        _repo.Verify(r => r.UpsertAsync(It.Is<Tranche>(t => t.Status == TrancheStatus.Paused), It.IsAny<CancellationToken>()),
            Times.Once);
        _audit.Verify(a => a.LogAsync("KorePaymentMirror.Paused", It.IsAny<object>()), Times.Once);
    }

    [Fact]
    public async Task PauseTrancheAsync_WhenTrancheMissing_Throws()
    {
        _repo.Setup(r => r.GetAsync("missing", It.IsAny<CancellationToken>())).ReturnsAsync((Tranche?)null);

        var svc = BuildService();
        var act = async () => await svc.PauseTrancheAsync("missing", "reason", "lick-sig-1");

        await act.Should().ThrowAsync<InvalidOperationException>();
    }

    // ---------------------------------------------------------------------------
    // v1.1 egress-outcome guard: mint MUST refuse when the rail did not positively
    // dispatch the payment. "Coin issue can happen on payment failure" — fail-closed.
    // ---------------------------------------------------------------------------

    [Theory]
    [InlineData(EgressOutcome.Nacked)]
    [InlineData(EgressOutcome.TimedOut)]
    [InlineData(EgressOutcome.Rejected)]
    [InlineData(EgressOutcome.Cancelled)]
    [InlineData(EgressOutcome.Unknown)]
    public async Task MintForPaymentAsync_WhenEgressOutcomeIsNotDispatched_RefusesAndAuditsAndDoesNotCallKmaOrChain(EgressOutcome outcome)
    {
        var svc = BuildService();
        var req = SampleMint(railName: "TEST_RAIL", outcome: outcome);

        var result = await svc.MintForPaymentAsync(req);

        result.Success.Should().BeFalse();
        result.Operation.Should().Be("mint");
        result.TransactionHash.Should().BeNull();
        result.ErrorMessage.Should().Contain("Dispatched");

        _audit.Verify(a => a.LogAsync("KorePaymentMirror.MintAborted.EgressFailed", It.IsAny<object>()),
            Times.Once, "egress-failure must be audited");
        _repo.Verify(r => r.GetAsync(It.IsAny<string>(), It.IsAny<CancellationToken>()),
            Times.Never, "egress-failure check must short-circuit before repository lookup");
        _kma.Verify(k => k.ResolveMirrorRecipientAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()),
            Times.Never, "egress-failure must NOT trigger KMA resolution");
        _chain.Verify(c => c.MintForPaymentAsync(
            It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(), It.IsAny<decimal>(),
            It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()),
            Times.Never, "egress-failure must NOT mint");
    }

    // ---------------------------------------------------------------------------
    // v1.1 per-rail toggle guard: each rail must be explicitly enabled in
    // KorePaymentMirror:RailToggles before any mint is permitted.
    // ---------------------------------------------------------------------------

    [Fact]
    public async Task MintForPaymentAsync_WhenRailToggleIsFalse_RefusesAndAuditsAndDoesNotCallKmaOrChain()
    {
        var options = new KorePaymentMirrorOptions
        {
            KoreStableAddress = "0x1111111111111111111111111111111111111111",
            MasterWalletReceiptAddress = string.Empty,
            RailToggleDefault = false,
            RailToggles = new(StringComparer.OrdinalIgnoreCase)
            {
                ["SOME_OTHER_RAIL"] = true
            }
        };
        var svc = BuildService(options);

        var result = await svc.MintForPaymentAsync(SampleMint(railName: "DISABLED_RAIL"));

        result.Success.Should().BeFalse();
        result.Operation.Should().Be("mint");
        result.ErrorMessage.Should().Contain("DISABLED_RAIL").And.Contain("not enabled");
        _audit.Verify(a => a.LogAsync("KorePaymentMirror.MintAborted.RailDisabled", It.IsAny<object>()), Times.Once);
        _kma.Verify(k => k.ResolveMirrorRecipientAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()),
            Times.Never);
    }

    [Fact]
    public async Task MintForPaymentAsync_WhenRailToggleIsTrue_PassesGuardAndProceedsToKma()
    {
        var options = new KorePaymentMirrorOptions
        {
            KoreStableAddress = "0x1111111111111111111111111111111111111111",
            MasterWalletReceiptAddress = string.Empty,
            RailToggleDefault = false,
            RailToggles = new(StringComparer.OrdinalIgnoreCase)
            {
                ["SARB_RTGS"] = true
            }
        };
        _repo.Setup(r => r.GetAsync("uetr-1", It.IsAny<CancellationToken>())).ReturnsAsync((Tranche?)null);
        _kma.Setup(k => k.ResolveMirrorRecipientAsync("kore-id-1", "ZA-FNB-1234567890", It.IsAny<CancellationToken>()))
            .ThrowsAsync(new KmaResolutionException("kore-id-1", "ZA-FNB-1234567890", "unreachable"));

        var svc = BuildService(options);
        var result = await svc.MintForPaymentAsync(SampleMint(railName: "SARB_RTGS"));

        // Toggle passed and the call reached KMA — KMA failure short-circuits the rest
        // (see KMA-fail-closed test above).
        result.Success.Should().BeFalse();
        _kma.Verify(k => k.ResolveMirrorRecipientAsync("kore-id-1", "ZA-FNB-1234567890", It.IsAny<CancellationToken>()), Times.Once);
        _audit.Verify(a => a.LogAsync("KorePaymentMirror.MintAborted.RailDisabled", It.IsAny<object>()), Times.Never);
    }

    [Fact]
    public async Task MintForPaymentAsync_WhenRailToggleLookupIsCaseInsensitive_PassesGuard()
    {
        var options = new KorePaymentMirrorOptions
        {
            KoreStableAddress = "0x1111111111111111111111111111111111111111",
            MasterWalletReceiptAddress = string.Empty,
            RailToggleDefault = false,
            RailToggles = new(StringComparer.OrdinalIgnoreCase) { ["sarb_rtgs"] = true }
        };
        _repo.Setup(r => r.GetAsync(It.IsAny<string>(), It.IsAny<CancellationToken>())).ReturnsAsync((Tranche?)null);
        _kma.Setup(k => k.ResolveMirrorRecipientAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ThrowsAsync(new KmaResolutionException("x", "y", "unreachable"));

        var svc = BuildService(options);
        var result = await svc.MintForPaymentAsync(SampleMint(railName: "SARB_RTGS"));

        _audit.Verify(a => a.LogAsync("KorePaymentMirror.MintAborted.RailDisabled", It.IsAny<object>()), Times.Never);
    }

    // ---------------------------------------------------------------------------
    // v1.1 event-bus / hub / teams / fleet wiring: every lifecycle transition must
    // publish a typed PaymentMirrorEvent through IPaymentMirrorEventPublisher.
    // ---------------------------------------------------------------------------

    [Fact]
    public async Task MintForPaymentAsync_OnSuccess_PublishesPaymentMirrorMintedEvent()
    {
        _kma.Setup(k => k.ResolveMirrorRecipientAsync("kore-id-1", "ZA-FNB-1234567890", It.IsAny<CancellationToken>()))
            .ReturnsAsync(new KmaResolutionResult("kore-id-1", "0xrecipient", null, "0xrecipient", false));
        _chain.Setup(c => c.MintForPaymentAsync(
                It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(),
                It.IsAny<decimal>(), It.IsAny<string>(), It.IsAny<string>(),
                It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync("0xmint");

        var svc = BuildService();
        var result = await svc.MintForPaymentAsync(SampleMint());

        result.Success.Should().BeTrue();
        _events.Verify(e => e.PublishAsync(
            It.Is<PaymentMirrorMintedEvent>(p => p.Uetr == "uetr-1" && p.TxHashMint == "0xmint"),
            It.IsAny<CancellationToken>()), Times.Once);
    }

    [Fact]
    public async Task MintForPaymentAsync_OnEgressFailure_PublishesPaymentMirrorMintAbortedEvent()
    {
        var svc = BuildService();
        var result = await svc.MintForPaymentAsync(
            SampleMint(railName: "TEST_RAIL", outcome: EgressOutcome.Nacked));

        result.Success.Should().BeFalse();
        _events.Verify(e => e.PublishAsync(
            It.Is<PaymentMirrorMintAbortedEvent>(p => p.Uetr == "uetr-1" && p.Reason == "EgressFailed"),
            It.IsAny<CancellationToken>()), Times.Once);
    }

    [Fact]
    public async Task MintForPaymentAsync_OnRailDisabled_PublishesPaymentMirrorMintAbortedEvent()
    {
        var options = new KorePaymentMirrorOptions
        {
            KoreStableAddress = "0x1111111111111111111111111111111111111111",
            MasterWalletReceiptAddress = string.Empty,
            RailToggleDefault = false
        };
        var svc = BuildService(options);

        var result = await svc.MintForPaymentAsync(SampleMint(railName: "DISABLED_RAIL"));

        result.Success.Should().BeFalse();
        _events.Verify(e => e.PublishAsync(
            It.Is<PaymentMirrorMintAbortedEvent>(p => p.Uetr == "uetr-1" && p.Reason == "RailDisabled"),
            It.IsAny<CancellationToken>()), Times.Once);
    }

    [Fact]
    public async Task RecordSettlementAsync_OnSuccess_PublishesPaymentMirrorSettledEvent()
    {
        var tranche = SampleTranche("uetr-1", TrancheStatus.Active);
        _repo.Setup(r => r.GetAsync("uetr-1", It.IsAny<CancellationToken>())).ReturnsAsync(tranche);
        _chain.Setup(c => c.RecordSettlementAsync("uetr-1", It.IsAny<DateTimeOffset>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync("0xsettle");

        var svc = BuildService();
        var result = await svc.RecordSettlementAsync(new MirrorSettleRequest(
            Uetr: "uetr-1",
            SettledAt: DateTimeOffset.UtcNow,
            LickSignature: "lick-sig-1"));

        result.Success.Should().BeTrue();
        _events.Verify(e => e.PublishAsync(
            It.Is<PaymentMirrorSettledEvent>(p => p.Uetr == "uetr-1" && p.TxHashSettle == "0xsettle"),
            It.IsAny<CancellationToken>()), Times.Once);
    }

    [Fact]
    public async Task RedeemForFiatAsync_OnSuccess_PublishesPaymentMirrorRedeemedEvent()
    {
        var tranche = SampleTranche("uetr-1", TrancheStatus.Active);
        _repo.Setup(r => r.GetAsync("uetr-1", It.IsAny<CancellationToken>())).ReturnsAsync(tranche);
        _chain.Setup(c => c.RedeemForFiatAsync("uetr-1", 50m, It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync("0xredeem");

        var svc = BuildService();
        var result = await svc.RedeemForFiatAsync(new MirrorRedeemRequest(
            Uetr: "uetr-1",
            Amount: 50m,
            DestinationBankAccount: "ZA-FNB-1234567890",
            LickSignature: "lick-sig-1"));

        result.Success.Should().BeTrue();
        _events.Verify(e => e.PublishAsync(
            It.Is<PaymentMirrorRedeemedEvent>(p => p.Uetr == "uetr-1" && p.Amount == 50m),
            It.IsAny<CancellationToken>()), Times.Once);
    }

    [Fact]
    public async Task BurnSellForProceedsAsync_OnSuccess_PublishesPaymentMirrorProceedsCapturedEvent()
    {
        var tranche = SampleTranche("uetr-1", TrancheStatus.Active);
        _repo.Setup(r => r.GetAsync("uetr-1", It.IsAny<CancellationToken>())).ReturnsAsync(tranche);
        _venue.Setup(v => v.SellMirrorTokensAsync("uetr-1", 25m, It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new VenueSellResult(
                Venue: "OKX",
                VenuePoolAddress: "0xpool",
                ProceedsAsset: "USDC",
                UsdcAmount: 25m,
                VenueTxRef: null));
        _chain.Setup(c => c.RecordProceedsCapturedAsync(
                "uetr-1", 25m, "0xpool", "USDC", 25m, It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync("0xproc");

        var svc = BuildService();
        var result = await svc.BurnSellForProceedsAsync(new MirrorBurnSellRequest(
            Uetr: "uetr-1",
            TokenAmount: 25m,
            PreferredVenue: "OKX",
            LickSignature: "lick-sig-1"));

        result.Success.Should().BeTrue();
        _events.Verify(e => e.PublishAsync(
            It.Is<PaymentMirrorProceedsCapturedEvent>(p =>
                p.Uetr == "uetr-1" && p.TokenAmount == 25m && p.Venue == "OKX"),
            It.IsAny<CancellationToken>()), Times.Once);
    }

    [Fact]
    public async Task CloseTrancheAsync_OnSuccess_PublishesPaymentMirrorClosedEvent()
    {
        var tranche = SampleTranche("uetr-1", TrancheStatus.Redeemed) with { Outstanding = 0m };
        _repo.Setup(r => r.GetAsync("uetr-1", It.IsAny<CancellationToken>())).ReturnsAsync(tranche);
        _chain.Setup(c => c.CloseTrancheAsync("uetr-1", It.IsAny<CancellationToken>()))
            .ReturnsAsync("0xclose");

        var svc = BuildService();
        var result = await svc.CloseTrancheAsync("uetr-1", "lick-sig-1");

        result.Success.Should().BeTrue();
        _events.Verify(e => e.PublishAsync(
            It.Is<PaymentMirrorClosedEvent>(p => p.Uetr == "uetr-1" && p.TxHashClose == "0xclose"),
            It.IsAny<CancellationToken>()), Times.Once);
    }

    [Fact]
    public async Task PauseTrancheAsync_OnSuccess_PublishesPaymentMirrorPausedEvent()
    {
        var tranche = SampleTranche("uetr-1", TrancheStatus.Active);
        _repo.Setup(r => r.GetAsync("uetr-1", It.IsAny<CancellationToken>())).ReturnsAsync(tranche);
        _chain.Setup(c => c.PauseTrancheAsync("uetr-1", "sentinel-flag", It.IsAny<CancellationToken>()))
            .ReturnsAsync("0xpause");

        var svc = BuildService();
        var result = await svc.PauseTrancheAsync("uetr-1", "sentinel-flag", "lick-sig-1");

        result.Success.Should().BeTrue();
        _events.Verify(e => e.PublishAsync(
            It.Is<PaymentMirrorPausedEvent>(p => p.Uetr == "uetr-1" && p.Reason == "sentinel-flag"),
            It.IsAny<CancellationToken>()), Times.Once);
    }
}
