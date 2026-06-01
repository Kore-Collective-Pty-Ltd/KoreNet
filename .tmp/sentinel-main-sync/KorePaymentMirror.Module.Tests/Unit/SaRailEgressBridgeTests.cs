using Common.Fabric.DLT;
using Common.Fabric.DLT.Models;
using FluentAssertions;
using KorePaymentMirror.Module.Integration;
using KorePaymentMirror.Module.Models;
using KorePaymentMirror.Module.Services;
using Microsoft.Extensions.Logging;
using Moq;
using Xunit;

namespace KorePaymentMirror.Module.Tests.Unit;

/// <summary>
/// Regression tests for the SA rail bridge that wraps the real <see cref="IBankRailAdapter"/>
/// (e.g. <c>Common.Fabric.DLT.SABankRailAdapter</c>) and chains a mint-at-egress call.
/// <para/>
/// Mint:Egress | Burn:Credit-or-Spend-or-Swap. The bridge must NEVER call the mint
/// listener when:
///   - the bank-rail call throws (transport / TLS / auth failure)
///   - the bank-rail returns a non-EXECUTED settlement status
///   - the rail produces an empty UETR
/// On positive ACK it must construct a <see cref="RailSyncEgressEvent"/> with
/// <see cref="EgressOutcome.Dispatched"/> and forward it to the listener.
/// </summary>
public class SaRailEgressBridgeTests
{
    private readonly Mock<IBankRailAdapter> _bankAdapter = new();
    private readonly Mock<IKorePaymentMirrorService> _mirror = new();

    public SaRailEgressBridgeTests()
    {
        _bankAdapter.SetupGet(b => b.BankId).Returns("FNB");
        _bankAdapter.SetupGet(b => b.SwiftCode).Returns("FIRNZAJJ");
    }

    private SaRailEgressBridge BuildBridge()
    {
        var listener = new RailSyncEgressListener(_mirror.Object, Mock.Of<ILogger<RailSyncEgressListener>>());
        return new SaRailEgressBridge(listener, Mock.Of<ILogger<SaRailEgressBridge>>());
    }

    private static BankRailEvidence MakeEvidence(string status, string uetr = "uetr-bridge-1")
        => new()
        {
            EvidenceId = "evid-1",
            TransactionId = "txn-1",
            KoreId = "kore-id-1",
            Uetr = uetr,
            BankReference = "BANKREF-1",
            SettlementStatus = status,
            CapturedAt = DateTimeOffset.UtcNow
        };

    [Fact]
    public async Task ExecuteAsync_WhenBankRailThrows_DoesNotMintAndReturnsRejected()
    {
        _bankAdapter
            .Setup(b => b.ExecuteTransferAsync(
                It.IsAny<string>(), It.IsAny<string>(), It.IsAny<decimal>(), It.IsAny<string>(),
                It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ThrowsAsync(new InvalidOperationException("rail unreachable"));

        var bridge = BuildBridge();
        var result = await bridge.ExecuteAsync(_bankAdapter.Object, "SARB_RTGS", "kore-id-1",
            "SRC", "DEST", 100m, "ZAR", "REF", "KORESTABLE", "lick");

        result.Success.Should().BeFalse();
        result.EgressOutcome.Should().Be(EgressOutcome.Rejected);
        result.MintResult.Should().BeNull();
        _mirror.Verify(m => m.MintForPaymentAsync(It.IsAny<MirrorMintRequest>(), It.IsAny<CancellationToken>()),
            Times.Never, "rail-side exception must NOT trigger a mint");
    }

    [Theory]
    [InlineData("NACK", EgressOutcome.Nacked)]
    [InlineData("REJECTED", EgressOutcome.Rejected)]
    [InlineData("TIMEOUT", EgressOutcome.TimedOut)]
    [InlineData("CANCELLED", EgressOutcome.Cancelled)]
    [InlineData("PENDING", EgressOutcome.Unknown)]
    [InlineData("", EgressOutcome.Unknown)]
    public async Task ExecuteAsync_WhenSettlementStatusIsNotExecuted_DoesNotMint(
        string settlementStatus, EgressOutcome expectedOutcome)
    {
        _bankAdapter
            .Setup(b => b.ExecuteTransferAsync(
                It.IsAny<string>(), It.IsAny<string>(), It.IsAny<decimal>(), It.IsAny<string>(),
                It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(MakeEvidence(settlementStatus));

        var bridge = BuildBridge();
        var result = await bridge.ExecuteAsync(_bankAdapter.Object, "SARB_RTGS", "kore-id-1",
            "SRC", "DEST", 100m, "ZAR", "REF", "KORESTABLE", "lick");

        result.Success.Should().BeFalse();
        result.EgressOutcome.Should().Be(expectedOutcome);
        result.MintResult.Should().BeNull();
        _mirror.Verify(m => m.MintForPaymentAsync(It.IsAny<MirrorMintRequest>(), It.IsAny<CancellationToken>()),
            Times.Never);
    }

    [Fact]
    public async Task ExecuteAsync_WhenRailExecutedButUetrEmpty_DoesNotMint()
    {
        _bankAdapter
            .Setup(b => b.ExecuteTransferAsync(
                It.IsAny<string>(), It.IsAny<string>(), It.IsAny<decimal>(), It.IsAny<string>(),
                It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(MakeEvidence("EXECUTED", uetr: ""));

        var bridge = BuildBridge();
        var result = await bridge.ExecuteAsync(_bankAdapter.Object, "SARB_RTGS", "kore-id-1",
            "SRC", "DEST", 100m, "ZAR", "REF", "KORESTABLE", "lick");

        result.Success.Should().BeFalse();
        _mirror.Verify(m => m.MintForPaymentAsync(It.IsAny<MirrorMintRequest>(), It.IsAny<CancellationToken>()),
            Times.Never);
    }

    [Fact]
    public async Task ExecuteAsync_OnPositiveAck_ForwardsDispatchedEgressEventToMintListener()
    {
        _bankAdapter
            .Setup(b => b.ExecuteTransferAsync(
                "SRC", "DEST", 100m, "ZAR", "REF", "kore-id-1", It.IsAny<CancellationToken>()))
            .ReturnsAsync(MakeEvidence("EXECUTED", uetr: "uetr-bridge-1"));

        MirrorMintRequest? captured = null;
        _mirror
            .Setup(m => m.MintForPaymentAsync(It.IsAny<MirrorMintRequest>(), It.IsAny<CancellationToken>()))
            .Callback<MirrorMintRequest, CancellationToken>((req, _) => captured = req)
            .ReturnsAsync(new MirrorOperationResult(true, "uetr-bridge-1", "mint", "0xabc", null, DateTimeOffset.UtcNow));

        var bridge = BuildBridge();
        var result = await bridge.ExecuteAsync(_bankAdapter.Object, "SARB_RTGS", "kore-id-1",
            "SRC", "DEST", 100m, "ZAR", "REF", "KORESTABLE", "lick");

        result.Success.Should().BeTrue();
        result.EgressOutcome.Should().Be(EgressOutcome.Dispatched);
        result.MintResult!.TransactionHash.Should().Be("0xabc");

        captured.Should().NotBeNull();
        captured!.Uetr.Should().Be("uetr-bridge-1");
        captured.RailName.Should().Be("SARB_RTGS");
        captured.EgressOutcome.Should().Be(EgressOutcome.Dispatched);
        captured.Amount.Should().Be(100m);
        captured.Currency.Should().Be("ZAR");
    }

    [Theory]
    [InlineData("EXECUTED", EgressOutcome.Dispatched)]
    [InlineData("executed", EgressOutcome.Dispatched)]
    [InlineData("DISPATCHED", EgressOutcome.Dispatched)]
    [InlineData("ACK", EgressOutcome.Dispatched)]
    [InlineData("ACCEPTED", EgressOutcome.Dispatched)]
    [InlineData("NACK", EgressOutcome.Nacked)]
    [InlineData("REJECTED", EgressOutcome.Rejected)]
    [InlineData("TIMEOUT", EgressOutcome.TimedOut)]
    [InlineData("TIMED_OUT", EgressOutcome.TimedOut)]
    [InlineData("CANCELLED", EgressOutcome.Cancelled)]
    [InlineData("CANCELED", EgressOutcome.Cancelled)]
    [InlineData("UNRECOGNISED", EgressOutcome.Unknown)]
    [InlineData("", EgressOutcome.Unknown)]
    [InlineData(null, EgressOutcome.Unknown)]
    public void MapSettlementStatusToOutcome_MapsKnownStrings(string? status, EgressOutcome expected)
    {
        SaRailEgressBridge.MapSettlementStatusToOutcome(status).Should().Be(expected);
    }

    [Theory]
    [InlineData("BANKREF", "WEBHOOK", "EVID", "BANKREF")]
    [InlineData("",        "WEBHOOK", "EVID", "WEBHOOK")]
    [InlineData(null,      "WEBHOOK", "EVID", "WEBHOOK")]
    [InlineData("",        "",        "EVID", "EVID")]
    [InlineData("   ",     "WEBHOOK", "EVID", "WEBHOOK")]
    [InlineData("",        "",        "",     "")]
    [InlineData(null,      null,      null,   "")]
    public void FirstNonEmpty_PrefersFirstNonEmptyOrWhitespaceValue(
        string? bankRef, string? webhook, string? evid, string expected)
    {
        // Regression: BankRailEvidence initialises these fields to string.Empty rather than null,
        // so the previous `BankReference ?? WebhookCorrelationId ?? EvidenceId` chain was dead
        // code (empty strings shadowed downstream fallbacks). FirstNonEmpty treats empty / whitespace
        // as missing so the first populated identifier wins.
        SaRailEgressBridge.FirstNonEmpty(bankRef, webhook, evid).Should().Be(expected);
    }
}
