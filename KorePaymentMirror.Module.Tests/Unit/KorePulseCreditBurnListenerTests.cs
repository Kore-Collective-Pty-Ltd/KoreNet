using FluentAssertions;
using KorePaymentMirror.Module.Integration;
using KorePaymentMirror.Module.Models;
using KorePaymentMirror.Module.Services;
using Microsoft.Extensions.Logging;
using Moq;
using Xunit;

namespace KorePaymentMirror.Module.Tests.Unit;

/// <summary>
/// Mint:Egress | Burn:Credit-or-Spend-or-Swap.
/// <para/>
/// The credit-confirmation listener triggers a settlement record \u2014 NEVER a mint.
/// This is the v1.1 hardening that renames the previous ingestion hook so it can never
/// be misread as a mint trigger. Banks withhold credit; tokens MUST already exist
/// (issued at egress) by the time this hook fires.
/// </summary>
public class KorePulseCreditBurnListenerTests
{
    private readonly Mock<IKorePaymentMirrorService> _mirror = new();

    private KorePulseCreditBurnListener BuildListener()
        => new(_mirror.Object, Mock.Of<ILogger<KorePulseCreditBurnListener>>());

    [Fact]
    public async Task OnCreditConfirmedAsync_CallsRecordSettlementAndNeverMints()
    {
        var creditedAt = DateTimeOffset.UtcNow;
        _mirror
            .Setup(m => m.RecordSettlementAsync(It.IsAny<MirrorSettleRequest>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new MirrorOperationResult(true, "uetr-credit-1", "settle", "0xset", null, DateTimeOffset.UtcNow));

        var listener = BuildListener();
        var evt = new KorePulseCreditConfirmationEvent(
            Uetr: "uetr-credit-1",
            CreditedAt: creditedAt,
            CreditedAmount: 250m,
            Currency: "ZAR",
            BankReference: "MT910-REF-99",
            LickSignature: "lick-sig-credit");

        var result = await listener.OnCreditConfirmedAsync(evt);

        result.Success.Should().BeTrue();
        result.Operation.Should().Be("settle");

        _mirror.Verify(m => m.RecordSettlementAsync(
            It.Is<MirrorSettleRequest>(r => r.Uetr == "uetr-credit-1" && r.SettledAt == creditedAt && r.LickSignature == "lick-sig-credit"),
            It.IsAny<CancellationToken>()),
            Times.Once);

        _mirror.Verify(m => m.MintForPaymentAsync(It.IsAny<MirrorMintRequest>(), It.IsAny<CancellationToken>()),
            Times.Never, "the credit hook MUST NOT mint \u2014 the mint already happened at egress");
    }
}
