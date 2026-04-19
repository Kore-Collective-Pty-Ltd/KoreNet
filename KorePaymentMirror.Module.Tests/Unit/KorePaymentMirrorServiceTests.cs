using Common.Fabric.Audit;
using Common.Fabric.Logging;
using FluentAssertions;
using KorePaymentMirror.Module.Config;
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

    private KorePaymentMirrorService BuildService()
    {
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
            Options.Create(new KorePaymentMirrorOptions
            {
                KoreStableAddress = "0x1111111111111111111111111111111111111111",
                MasterWalletReceiptAddress = string.Empty
            }));
    }

    private static MirrorMintRequest SampleMint(string uetr = "uetr-1") => new(
        Uetr: uetr,
        CustomerKoreId: "kore-id-1",
        DestinationBankAccount: "ZA-FNB-1234567890",
        Asset: "KORESTABLE",
        Amount: 100m,
        Currency: "USD",
        RailRef: "rail-ref-1",
        LickSignature: "lick-sig-1");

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
}
