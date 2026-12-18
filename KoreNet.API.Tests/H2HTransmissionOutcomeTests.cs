using Fabric.Data.Data.Models;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// OmegaEternal on the Capitec and Standard Bank H2H paths: a provably
/// untransmitted instruction releases its funds reservation; an unknown outcome
/// holds it pending reconciliation.
/// </summary>
public sealed class H2HTransmissionOutcomeTests
{
    private const string Uetr = "7a1c2b3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d";

    private static Mock<ITreasuryReservationService> Reservations()
    {
        var reservations = new Mock<ITreasuryReservationService>();
        reservations
            .Setup(r => r.PrepareReservationAsync(It.IsAny<PrepareReservationCommand>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new PrepareReservationResult(new TreasuryReservation
            {
                ReservationId = "RES-H2H",
                VaultId = "VAULT-H2H",
                Currency = "ZAR",
                Amount = 5_000m,
                Status = ReservationStatus.Reserved,
            }, false));
        return reservations;
    }

    private static void AssertReleased(Mock<ITreasuryReservationService> reservations, bool released) =>
        reservations.Verify(
            r => r.ReleaseReservationAsync("RES-H2H", It.IsAny<string>(), It.IsAny<CancellationToken>()),
            released ? Times.Once() : Times.Never());

    [Theory]
    [InlineData(false, true)]
    [InlineData(null, false)]
    [InlineData(true, false)]
    public async Task Capitec_releases_the_reservation_only_when_provably_not_transmitted(bool? transmitted, bool released)
    {
        var api = new Mock<ICapitecH2HApiService>();
        api.Setup(a => a.SubmitH2HPain001Async(It.IsAny<CapitecIso20022InitiationRequest>(), It.IsAny<CapitecRail>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new CapitecIso20022InitiationResult { Success = false, Transmitted = transmitted, Error = "failed" });
        var reservations = Reservations();
        var service = new CapitecIso20022OrchestrationService(
            api.Object, new CapitecIso20022AckStore(), Mock.Of<IISO20022OrchestratorService>(),
            Mock.Of<KoreNet.API.Services.Capitec.ICapitecBankAckPersister>(), reservations.Object,
            Omega777TestStack.Boundary(), new ConfigurationBuilder().Build(),
            NullLogger<CapitecIso20022OrchestrationService>.Instance);

        var result = await service.SubmitPain001Async(new CapitecIso20022InitiationRequest
        {
            Pain001Xml = "<Document/>", Uetr = Uetr, Amount = 5_000m, Currency = "ZAR", SourceVaultId = "VAULT-H2H",
        });

        Assert.False(result.Success);
        AssertReleased(reservations, released);
    }

    [Theory]
    [InlineData(false, true)]
    [InlineData(null, false)]
    [InlineData(true, false)]
    public async Task StandardBank_releases_the_reservation_only_when_provably_not_transmitted(bool? transmitted, bool released)
    {
        var api = new Mock<IStandardBankApiService>();
        api.Setup(a => a.SubmitH2HPain001Async(It.IsAny<StandardBankIso20022InitiationRequest>(), It.IsAny<StandardBankRail>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new StandardBankIso20022InitiationResult { Success = false, Transmitted = transmitted, Error = "failed" });
        var reservations = Reservations();
        var service = new StandardBankIso20022OrchestrationService(
            api.Object, new StandardBankIso20022AckStore(), Mock.Of<IISO20022OrchestratorService>(),
            Mock.Of<KoreNet.API.Services.StandardBank.IStandardBankBankAckPersister>(), reservations.Object,
            Omega777TestStack.Boundary(), new ConfigurationBuilder().Build(),
            NullLogger<StandardBankIso20022OrchestrationService>.Instance);

        var result = await service.SubmitPain001Async(new StandardBankIso20022InitiationRequest
        {
            Pain001Xml = "<Document/>", Uetr = Uetr, Amount = 5_000m, Currency = "ZAR", SourceVaultId = "VAULT-H2H",
        });

        Assert.False(result.Success);
        AssertReleased(reservations, released);
    }
}
