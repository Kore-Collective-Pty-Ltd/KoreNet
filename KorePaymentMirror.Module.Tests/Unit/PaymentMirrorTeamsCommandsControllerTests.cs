using FluentAssertions;
using KorePaymentMirror.Module.Controllers;
using KorePaymentMirror.Module.Models;
using KorePaymentMirror.Module.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KorePaymentMirror.Module.Tests.Unit;

/// <summary>
/// Inbound 2-way Teams integration: verifies the /mirror slash-command surface
/// (status / pause / close) wires through to <see cref="IKorePaymentMirrorService"/>
/// with LICK enforcement on privileged verbs.
/// </summary>
public class PaymentMirrorTeamsCommandsControllerTests
{
    private readonly Mock<IKorePaymentMirrorService> _mirror = new();

    private PaymentMirrorTeamsCommandsController Build() =>
        new(_mirror.Object, NullLogger<PaymentMirrorTeamsCommandsController>.Instance);

    private static Tranche SampleTranche(string uetr) => new(
        Uetr: uetr,
        CustomerKoreId: "kore-id-1",
        Asset: "KORESTABLE",
        Recipient: "0xrecipient",
        DestinationVault: "0xvault",
        MintedAmount: 100m,
        Outstanding: 100m,
        FiatRedeemed: 0m,
        ProceedsCaptured: 0m,
        MintedAt: DateTimeOffset.UtcNow,
        SettledAt: null,
        Status: TrancheStatus.Active,
        RailRef: "rail-ref-1",
        TxHashMint: "0xmint",
        TxHashSettle: null,
        TxHashRedeem: null,
        TxHashProceeds: null,
        ReceiptNftTokenId: null);

    [Fact]
    public async Task Status_WithoutLickSignature_ReturnsUnauthorized()
    {
        // Devin Review 🚩 regression guard: the /mirror status endpoint must not
        // leak tranche state (customer KoreID, rail refs, minted/outstanding) to
        // unauthenticated callers. LICK enforcement applies to every verb now.
        var ctrl = Build();
        var result = await ctrl.HandleCommandAsync(
            new PaymentMirrorTeamsCommandRequest("/mirror status uetr-1"), CancellationToken.None);

        result.Should().BeOfType<UnauthorizedObjectResult>();
        _mirror.Verify(m => m.GetTrancheAsync(
            It.IsAny<string>(), It.IsAny<CancellationToken>()),
            Times.Never, "must NOT resolve tranche state without LICK signature");
    }

    [Fact]
    public async Task Status_WithLickSignature_WhenTrancheExists_ReturnsOkWithSummary()
    {
        _mirror.Setup(m => m.GetTrancheAsync("uetr-1", It.IsAny<CancellationToken>()))
            .ReturnsAsync(SampleTranche("uetr-1"));

        var ctrl = Build();
        var result = await ctrl.HandleCommandAsync(
            new PaymentMirrorTeamsCommandRequest(
                "/mirror status uetr-1",
                LickSignature: "lick-sig-1"),
            CancellationToken.None);

        var ok = result.Should().BeOfType<OkObjectResult>().Subject;
        var body = ok.Value.Should().BeOfType<PaymentMirrorTeamsCommandResponse>().Subject;
        body.Text.Should().Contain("uetr-1").And.Contain("Active");
    }

    [Fact]
    public async Task Status_WithLickSignature_WhenTrancheMissing_ReturnsOkWithNotFoundMessage()
    {
        _mirror.Setup(m => m.GetTrancheAsync("missing", It.IsAny<CancellationToken>()))
            .ReturnsAsync((Tranche?)null);

        var ctrl = Build();
        var result = await ctrl.HandleCommandAsync(
            new PaymentMirrorTeamsCommandRequest(
                "/mirror status missing",
                LickSignature: "lick-sig-1"),
            CancellationToken.None);

        var ok = result.Should().BeOfType<OkObjectResult>().Subject;
        var body = ok.Value.Should().BeOfType<PaymentMirrorTeamsCommandResponse>().Subject;
        body.Text.Should().Contain("No mirror tranche").And.Contain("missing");
    }

    [Fact]
    public async Task Pause_WithoutLickSignature_ReturnsUnauthorized()
    {
        var ctrl = Build();
        var result = await ctrl.HandleCommandAsync(
            new PaymentMirrorTeamsCommandRequest("/mirror pause uetr-1 sentinel-flag"),
            CancellationToken.None);

        result.Should().BeOfType<UnauthorizedObjectResult>();
        _mirror.Verify(m => m.PauseTrancheAsync(
            It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()),
            Times.Never, "must NOT pause without LICK signature");
    }

    [Fact]
    public async Task Pause_WithLickSignature_DispatchesAndReturnsOk()
    {
        _mirror.Setup(m => m.PauseTrancheAsync("uetr-1", "sentinel-flag", "lick-sig-1", It.IsAny<CancellationToken>()))
            .ReturnsAsync(new MirrorOperationResult(
                Success: true,
                Uetr: "uetr-1",
                Operation: "pause",
                TransactionHash: "0xpause",
                ErrorMessage: null,
                Timestamp: DateTimeOffset.UtcNow));

        var ctrl = Build();
        var result = await ctrl.HandleCommandAsync(
            new PaymentMirrorTeamsCommandRequest(
                "/mirror pause uetr-1 sentinel-flag",
                LickSignature: "lick-sig-1"),
            CancellationToken.None);

        var ok = result.Should().BeOfType<OkObjectResult>().Subject;
        var body = ok.Value.Should().BeOfType<PaymentMirrorTeamsCommandResponse>().Subject;
        body.Text.Should().Contain("Paused").And.Contain("0xpause");
    }

    [Fact]
    public async Task Close_WithoutLickSignature_ReturnsUnauthorized()
    {
        var ctrl = Build();
        var result = await ctrl.HandleCommandAsync(
            new PaymentMirrorTeamsCommandRequest("/mirror close uetr-1"),
            CancellationToken.None);

        result.Should().BeOfType<UnauthorizedObjectResult>();
        _mirror.Verify(m => m.CloseTrancheAsync(
            It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()),
            Times.Never, "must NOT close without LICK signature");
    }

    [Fact]
    public async Task Close_WithLickSignature_DispatchesAndReturnsOk()
    {
        _mirror.Setup(m => m.CloseTrancheAsync("uetr-1", "lick-sig-1", It.IsAny<CancellationToken>()))
            .ReturnsAsync(new MirrorOperationResult(
                Success: true,
                Uetr: "uetr-1",
                Operation: "close",
                TransactionHash: "0xclose",
                ErrorMessage: null,
                Timestamp: DateTimeOffset.UtcNow));

        var ctrl = Build();
        var result = await ctrl.HandleCommandAsync(
            new PaymentMirrorTeamsCommandRequest("/mirror close uetr-1", LickSignature: "lick-sig-1"),
            CancellationToken.None);

        var ok = result.Should().BeOfType<OkObjectResult>().Subject;
        var body = ok.Value.Should().BeOfType<PaymentMirrorTeamsCommandResponse>().Subject;
        body.Text.Should().Contain("Closed").And.Contain("0xclose");
    }

    [Theory]
    // These shapes fail parse before the dispatcher ever sees a verb, so LICK
    // enforcement does not apply — empty/garbled input returns BadRequest even
    // when unauthenticated.
    [InlineData("")]
    [InlineData("   ")]
    [InlineData("/mirror")]
    [InlineData("/notmirror status uetr-1")]
    public async Task MalformedCommand_ReturnsBadRequest(string text)
    {
        var ctrl = Build();
        var result = await ctrl.HandleCommandAsync(
            new PaymentMirrorTeamsCommandRequest(text), CancellationToken.None);

        result.Should().BeOfType<BadRequestObjectResult>();
    }

    [Fact]
    public async Task UnknownVerb_WithLickSignature_ReturnsBadRequest()
    {
        // Authenticated-but-unknown verb should still return BadRequest so clients
        // can distinguish an auth problem (401) from a typo (400).
        var ctrl = Build();
        var result = await ctrl.HandleCommandAsync(
            new PaymentMirrorTeamsCommandRequest(
                "/mirror unknown uetr-1",
                LickSignature: "lick-sig-1"),
            CancellationToken.None);

        result.Should().BeOfType<BadRequestObjectResult>();
    }

    [Fact]
    public async Task UnknownVerb_WithoutLickSignature_ReturnsUnauthorized()
    {
        // Devin Review 🚩 regression guard: before any dispatcher branch, the LICK
        // check must fire, so even unknown verbs cannot be used to probe the API
        // surface without a signature.
        var ctrl = Build();
        var result = await ctrl.HandleCommandAsync(
            new PaymentMirrorTeamsCommandRequest("/mirror unknown uetr-1"),
            CancellationToken.None);

        result.Should().BeOfType<UnauthorizedObjectResult>();
    }
}
