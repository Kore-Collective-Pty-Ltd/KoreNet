using System;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data.Models;
using KoreNet.API.Models;
using KoreNet.API.Models.ISO20022;
using KoreNet.API.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class FnbIso20022ReservationTests
{
    private const string Vault = "FNB-ZAR-VAULT-TREASURY-627921";
    private const string Uetr = "52b6e48f-7ca3-4f6d-ad47-246ba8e9e7b6";

    [Fact]
    public async Task Dispatch_WithoutSourceVault_IsRejectedBeforeTransmission()
    {
        var fnb = new Mock<IFnbApiService>(MockBehavior.Strict);
        var reservations = new Mock<ITreasuryReservationService>(MockBehavior.Strict);

        var result = await Build(fnb, reservations).SubmitPain001Async(Request(vault: null));

        Assert.False(result.Success);
        Assert.Contains("sourceVaultId", result.Error);
        // Strict mocks: transmitting or reserving would have thrown.
        fnb.VerifyNoOtherCalls();
        reservations.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task Dispatch_ReservesBeforeTransmitting()
    {
        var order = new System.Collections.Generic.List<string>();
        var fnb = new Mock<IFnbApiService>();
        var reservations = new Mock<ITreasuryReservationService>();

        reservations
            .Setup(r => r.PrepareReservationAsync(It.IsAny<PrepareReservationCommand>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(Prepared())
            .Callback(() => order.Add("reserve"));
        fnb
            .Setup(f => f.SubmitCrossBorderPain001Async(It.IsAny<FnbIso20022InitiationRequest>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new FnbIso20022InitiationResult { Success = true, FnbPaymentId = "FNB-1" })
            .Callback(() => order.Add("submit"));

        var result = await Build(fnb, reservations).SubmitPain001Async(Request());

        Assert.True(result.Success);
        Assert.Equal(new[] { "reserve", "submit" }, order);
    }

    [Fact]
    public async Task Dispatch_ReservationFailure_DoesNotTransmit()
    {
        var fnb = new Mock<IFnbApiService>(MockBehavior.Strict);
        var reservations = new Mock<ITreasuryReservationService>();
        reservations
            .Setup(r => r.PrepareReservationAsync(It.IsAny<PrepareReservationCommand>(), It.IsAny<CancellationToken>()))
            .ThrowsAsync(new InvalidOperationException("INSUFFICIENT_FUNDS"));

        var result = await Build(fnb, reservations).SubmitPain001Async(Request());

        Assert.False(result.Success);
        fnb.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task Dispatch_ProvablyNotTransmitted_ReleasesTheReservation()
    {
        var fnb = new Mock<IFnbApiService>();
        var reservations = new Mock<ITreasuryReservationService>();
        reservations
            .Setup(r => r.PrepareReservationAsync(It.IsAny<PrepareReservationCommand>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(Prepared());
        fnb
            .Setup(f => f.SubmitCrossBorderPain001Async(It.IsAny<FnbIso20022InitiationRequest>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new FnbIso20022InitiationResult { Success = false, Transmitted = false, Error = "bank rejected" });

        var result = await Build(fnb, reservations).SubmitPain001Async(Request());

        Assert.False(result.Success);
        reservations.Verify(
            r => r.ReleaseReservationAsync("RES-1", It.IsAny<string>(), It.IsAny<CancellationToken>()),
            Times.Once);
    }

    [Fact]
    public async Task Dispatch_UnknownTransmissionOutcome_HoldsTheReservationPendingReconciliation()
    {
        var fnb = new Mock<IFnbApiService>();
        var reservations = new Mock<ITreasuryReservationService>();
        reservations
            .Setup(r => r.PrepareReservationAsync(It.IsAny<PrepareReservationCommand>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(Prepared());
        fnb
            .Setup(f => f.SubmitCrossBorderPain001Async(It.IsAny<FnbIso20022InitiationRequest>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new FnbIso20022InitiationResult { Success = false, Transmitted = null, Error = "connection reset" });

        var result = await Build(fnb, reservations).SubmitPain001Async(Request());

        Assert.False(result.Success);
        reservations.Verify(
            r => r.ReleaseReservationAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()),
            Times.Never);
    }

    [Fact]
    public async Task ReservationTtl_ExceedsTheFifteenMinuteServiceDefault()
    {
        PrepareReservationCommand? captured = null;
        var fnb = new Mock<IFnbApiService>();
        var reservations = new Mock<ITreasuryReservationService>();
        reservations
            .Setup(r => r.PrepareReservationAsync(It.IsAny<PrepareReservationCommand>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(Prepared())
            .Callback<PrepareReservationCommand, CancellationToken>((c, _) => captured = c);
        fnb
            .Setup(f => f.SubmitCrossBorderPain001Async(It.IsAny<FnbIso20022InitiationRequest>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new FnbIso20022InitiationResult { Success = true });

        await Build(fnb, reservations).SubmitPain001Async(Request());

        Assert.NotNull(captured);
        // The 15-minute default would expire while the bank acknowledgement is outstanding.
        Assert.True(captured!.Ttl > TimeSpan.FromHours(1));
        Assert.Equal($"fnb-iso20022:{Uetr}", captured.IdempotencyKey);
        Assert.Equal(Vault, captured.VaultId);
        Assert.Equal(10_000_000m, captured.Amount);
    }

    [Fact]
    public async Task ReservationNotRequired_AllowsDispatchWithoutAVault()
    {
        var fnb = new Mock<IFnbApiService>();
        var reservations = new Mock<ITreasuryReservationService>(MockBehavior.Strict);
        fnb
            .Setup(f => f.SubmitCrossBorderPain001Async(It.IsAny<FnbIso20022InitiationRequest>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new FnbIso20022InitiationResult { Success = true });

        var svc = Build(fnb, reservations, new() { ["FnbApi:RequireReservation"] = "false" });
        var result = await svc.SubmitPain001Async(Request(vault: null));

        Assert.True(result.Success);
        reservations.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task Dispatch_RejectedBeforeTransmission_ReportsNotTransmitted()
    {
        var fnb = new Mock<IFnbApiService>(MockBehavior.Strict);
        var reservations = new Mock<ITreasuryReservationService>(MockBehavior.Strict);

        var result = await Build(fnb, reservations).SubmitPain001Async(Request(vault: null));

        Assert.False(result.Success);
        Assert.Equal(false, result.Transmitted);
    }

    [Fact]
    public async Task TransmissionSuccess_IsNotEvidenceOfABankPosting()
    {
        var fnb = new Mock<IFnbApiService>();
        var reservations = new Mock<ITreasuryReservationService>();
        reservations
            .Setup(r => r.PrepareReservationAsync(It.IsAny<PrepareReservationCommand>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(Prepared());
        fnb
            .Setup(f => f.SubmitCrossBorderPain001Async(It.IsAny<FnbIso20022InitiationRequest>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new FnbIso20022InitiationResult
            {
                Success = true,
                Transmitted = true,
                FnbPaymentId = "FNB-1",
                Status = "SUBMITTED",
            });

        var result = await Build(fnb, reservations).SubmitPain001Async(Request());

        // FNB answers 2xx with an instruction id and can still reject on pain.002,
        // so nothing here may be read as accepted, posted, settled or available.
        Assert.Equal(true, result.Transmitted);
        Assert.DoesNotContain(
            result.Status,
            new[] { "ACCP", "ACCC", "POSTED", "SETTLED", "AVAILABLE", "SPENDABLE" },
            StringComparer.OrdinalIgnoreCase);
    }

    [Fact]
    public void AckState_IsNotCompleteUntilBothAcksAreAccepted()
    {
        var acked = new FnbIso20022AckState
        {
            Uetr = Uetr,
            Pain002 = new FnbIso20022AckRecord { GroupStatus = "ACCP" },
        };

        // One acknowledgement is not confirmation; pacs.002 ACCC is still outstanding.
        Assert.False(acked.IsComplete);
        Assert.False(acked.IsRejected);
    }

    private static PrepareReservationResult Prepared() =>
        new(new TreasuryReservation
        {
            ReservationId = "RES-1",
            VaultId = Vault,
            Currency = "ZAR",
            Amount = 10_000_000m,
            Status = ReservationStatus.Reserved,
        }, false);

    private static FnbIso20022InitiationRequest Request(string? vault = Vault) => new()
    {
        Pain001Xml = "<Document/>",
        Uetr = Uetr,
        RunbookId = "RB-FNB-4ONE7-R10M-001",
        Amount = 10_000_000m,
        Currency = "ZAR",
        SourceVaultId = vault,
    };

    private static FnbIso20022OrchestrationService Build(
        Mock<IFnbApiService> fnb,
        Mock<ITreasuryReservationService> reservations,
        System.Collections.Generic.Dictionary<string, string?>? config = null) =>
        new(
            fnb.Object,
            new FnbIso20022AckStore(),
            Mock.Of<IISO20022OrchestratorService>(),
            reservations.Object,
            Omega777TestStack.Boundary(),
            new ConfigurationBuilder()
                .AddInMemoryCollection(config ?? new System.Collections.Generic.Dictionary<string, string?>())
                .Build(),
            NullLogger<FnbIso20022OrchestrationService>.Instance);
}
