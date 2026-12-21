using Fabric.Data.Data.Models;
using KoreNet.API.Services;
using KoreNet.API.Workers;
using KoreNet.API.Workers.Rails;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// PayShap carries a PASA ceiling of R56 000 per transaction. Rail selection in
/// <see cref="KoreNet.API.Workers.MovementOrchestratorWorker"/> is first-match-wins over the
/// registered providers, and PayShap is registered ahead of the catch-all rail. A provider that
/// claims a transfer it cannot execute therefore strands it: dispatch rejects it on every
/// attempt, the retry budget is spent on a failure that can never succeed, and the transfer
/// dead-letters without ever being offered to a rail able to carry the value.
///
/// These tests pin the distinction between claiming a transfer and being able to settle it.
/// </summary>
public sealed class PayShapRailProviderLimitTests
{
    private static readonly TreasuryRecipient Recipient = new()
    {
        RecipientCode = "ZA-BENEFICIARY-001",
        Provider = "SBZAZAJJ",
        AccountIdentifier = "1234567890"
    };

    /// <summary>
    /// Fails the test if the rail attempts to reach the network. An over-limit amount must be
    /// refused locally, not sent and rejected by PASA.
    /// </summary>
    private sealed class UnreachablePayShapService : IPayShapService
    {
        public Task<PayShapPaymentResult> SendInstantPaymentAsync(PayShapPaymentRequest request, CancellationToken ct = default)
            => throw new InvalidOperationException("PayShap network was called for an amount above the PASA ceiling.");

        public Task<PayShapRtpResult> CreateRequestToPayAsync(PayShapRtpRequest request, CancellationToken ct = default)
            => throw new NotSupportedException();

        public Task<PayShapProxyResult> ResolveProxyAsync(string proxyType, string proxyValue, CancellationToken ct = default)
            => throw new NotSupportedException();

        public Task<PayShapTransactionStatus> GetTransactionStatusAsync(string txnId, CancellationToken ct = default)
            => throw new NotSupportedException();

        public Task<PayShapQrResult> GenerateQrCodeAsync(string beneficiaryAccount, string beneficiaryBank, decimal amount, string reference, CancellationToken ct = default)
            => throw new NotSupportedException();

        public PayShapParticipantBank[] GetParticipatingBanks() => Array.Empty<PayShapParticipantBank>();
    }

    /// <summary>Stands in for the catch-all rail registered after PayShap.</summary>
    private sealed class CatchAllRail : IMovementRailProvider
    {
        public string ProviderKey => "CATCH_ALL";

        public bool CanHandle(TreasuryTransfer transfer) => true;

        public Task<RailDispatchResult> DispatchAsync(TreasuryTransfer transfer, TreasuryRecipient recipient, CancellationToken ct)
            => Task.FromResult(new RailDispatchResult { Success = true, Uetr = Guid.NewGuid().ToString(), Provider = ProviderKey });
    }

    private static PayShapRailProvider CreateProvider() =>
        new(new UnreachablePayShapService(), NullLogger<PayShapRailProvider>.Instance);

    private static TreasuryTransfer CreateTransfer(decimal amount, string? provider = null, string? method = null) => new()
    {
        TransferId = "ZA-TRANSFER-001",
        Currency = "ZAR",
        Amount = amount,
        Provider = provider,
        Method = method,
        ToRecipientCode = Recipient.RecipientCode,
        TransferType = "T+0"
    };

    [Theory]
    [InlineData(56_000.01)]
    [InlineData(100_000)]
    [InlineData(29_900_000)]
    public void DoesNotClaimZarInferredFromCurrencyAboveThePasaCeiling(decimal amount)
    {
        // No Provider set, so PayShap is inferred purely from the currency being ZAR.
        // It must decline, leaving the transfer available to a rail that can carry it.
        Assert.False(CreateProvider().CanHandle(CreateTransfer(amount)));
    }

    [Theory]
    [InlineData(0.01)]
    [InlineData(1_500)]
    [InlineData(56_000)]
    public void ClaimsZarInferredFromCurrencyUpToAndIncludingTheCeiling(decimal amount)
    {
        Assert.True(CreateProvider().CanHandle(CreateTransfer(amount)));
    }

    [Fact]
    public void ClaimsAnExplicitPayShapInstructionAtAnyAmount()
    {
        // An operator who names the rail gets an explicit refusal rather than a silent
        // reroute onto a rail they did not ask for.
        Assert.True(CreateProvider().CanHandle(CreateTransfer(50_000m, provider: "PayShap")));
        Assert.True(CreateProvider().CanHandle(CreateTransfer(50_000m, method: "PAYSHAP")));
        Assert.True(CreateProvider().CanHandle(CreateTransfer(50_000m, method: "RTP")));
    }

    [Fact]
    public async Task RefusesAnExplicitOverLimitInstructionWithoutCallingTheNetwork()
    {
        var result = await CreateProvider().DispatchAsync(
            CreateTransfer(100_000m, provider: "PayShap"), Recipient, CancellationToken.None);

        Assert.False(result.Success);
        Assert.Null(result.Uetr);
        Assert.Contains("exceeds limit", result.Error);
    }

    [Fact]
    public async Task LargeZarTransferReachesTheCatchAllRailInsteadOfDeadLettering()
    {
        // Mirrors MovementOrchestratorWorker: rails.FirstOrDefault(r => r.CanHandle(transfer)),
        // in the registration order used by Program.cs, where PayShap precedes the catch-all.
        var rails = new List<IMovementRailProvider> { CreateProvider(), new CatchAllRail() };
        var transfer = CreateTransfer(29_900_000m);

        var selected = rails.FirstOrDefault(r => r.CanHandle(transfer));

        Assert.NotNull(selected);
        Assert.Equal("CATCH_ALL", selected!.ProviderKey);

        var result = await selected.DispatchAsync(transfer, Recipient, CancellationToken.None);
        Assert.True(result.Success);
    }

    [Fact]
    public void SmallZarTransferStillPrefersPayShapOverTheCatchAll()
    {
        var rails = new List<IMovementRailProvider> { CreateProvider(), new CatchAllRail() };

        var selected = rails.FirstOrDefault(r => r.CanHandle(CreateTransfer(2_500m)));

        Assert.Equal("PAYSHAP", selected!.ProviderKey);
    }
}
