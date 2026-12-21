using System.Security.Cryptography;
using System.Text;
using KoreNet.API.Models;
using KoreNet.API.Services;
using KoreNet.API.Services.Omega777;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class FnbIso20022DispatchIntegrityTests
{
    private const string Uetr = "4d36e96e-e325-4a2a-8d20-1f27a51bb951";
    private const string Pain001 = "<Document>instruction</Document>";

    [Fact]
    public async Task Dispatch_DigestMismatch_RejectsBeforeTouchingTheBankApi()
    {
        var fnbApi = new Mock<IFnbApiService>(MockBehavior.Strict);
        var service = BuildService(fnbApi);

        var result = await service.DispatchFourOne7Async(new FourOne7FnbDispatchRequest
        {
            RunbookId = "RB-FNB-4ONE7-R10M-001",
            Pain001Xml = Pain001,
            Pain001Sha256 = Sha256("<Document>something-else</Document>"),
            Uetr = Uetr
        });

        Assert.False(result.Success);
        Assert.False(result.Transmitted);
        Assert.Equal("pain001Sha256 does not match pain001Xml", result.Error);
        fnbApi.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task Dispatch_DigestMatches_PassesTheIntegrityGate()
    {
        var fnbApi = BuildApi();
        var service = BuildService(fnbApi);

        var result = await service.DispatchFourOne7Async(new FourOne7FnbDispatchRequest
        {
            RunbookId = "RB-FNB-4ONE7-R10M-001",
            Pain001Xml = Pain001,
            Pain001Sha256 = Sha256(Pain001),
            Uetr = Uetr,
            WaitForAcks = false
        });

        Assert.NotEqual("pain001Sha256 does not match pain001Xml", result.Error);
    }

    [Fact]
    public async Task Dispatch_DigestOmitted_StillAcceptedForExistingCallers()
    {
        var fnbApi = BuildApi();
        var service = BuildService(fnbApi);

        var result = await service.DispatchFourOne7Async(new FourOne7FnbDispatchRequest
        {
            RunbookId = "RB-FNB-4ONE7-R10M-001",
            Pain001Xml = Pain001,
            Uetr = Uetr,
            WaitForAcks = false
        });

        Assert.NotEqual("pain001Sha256 does not match pain001Xml", result.Error);
    }

    [Fact]
    public async Task Dispatch_DigestCaseAndWhitespaceInsensitive()
    {
        var fnbApi = BuildApi();
        var service = BuildService(fnbApi);

        var result = await service.DispatchFourOne7Async(new FourOne7FnbDispatchRequest
        {
            RunbookId = "RB-FNB-4ONE7-R10M-001",
            Pain001Xml = Pain001,
            Pain001Sha256 = "  " + Sha256(Pain001).ToUpperInvariant() + "  ",
            Uetr = Uetr,
            WaitForAcks = false
        });

        Assert.NotEqual("pain001Sha256 does not match pain001Xml", result.Error);
    }

    [Fact]
    public async Task Dispatch_MissingPain001_IsStillRejected()
    {
        var fnbApi = new Mock<IFnbApiService>(MockBehavior.Strict);
        var service = BuildService(fnbApi);

        var result = await service.DispatchFourOne7Async(new FourOne7FnbDispatchRequest
        {
            RunbookId = "RB-FNB-4ONE7-R10M-001",
            Uetr = Uetr
        });

        Assert.False(result.Success);
        Assert.Equal("pain001Xml and uetr are required", result.Error);
        fnbApi.VerifyNoOtherCalls();
    }

    private static string Sha256(string value) =>
        Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(value))).ToLowerInvariant();

    private static Mock<IFnbApiService> BuildApi()
    {
        var fnbApi = new Mock<IFnbApiService>();
        fnbApi
            .Setup(api => api.SubmitCrossBorderPain001Async(
                It.IsAny<FnbIso20022InitiationRequest>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new FnbIso20022InitiationResult { Success = true });
        return fnbApi;
    }

    private static FnbIso20022OrchestrationService BuildService(
        Mock<IFnbApiService> fnbApi, Omega777BankBoundary? boundary = null, bool requireReservation = true) =>
        new(
            fnbApi.Object,
            new FnbIso20022AckStore(),
            Mock.Of<IISO20022OrchestratorService>(),
            Mock.Of<ITreasuryReservationService>(),
            boundary ?? Omega777TestStack.Boundary(activateRoutes: false),
            new ConfigurationBuilder()
                .AddInMemoryCollection(new Dictionary<string, string?>
                {
                    ["FnbApi:RequireReservation"] = requireReservation ? "true" : "false",
                })
                .Build(),
            NullLogger<FnbIso20022OrchestrationService>.Instance);

    private static FnbIso20022InitiationRequest Initiation(decimal amount = 500m) => new()
    {
        Pain001Xml = Pain001,
        Uetr = Uetr,
        Amount = amount,
        Currency = "ZAR",
        BeneficiaryAccount = "62000000001",
        CorrelationId = "corr-fnb",
    };

    [Fact]
    public async Task Submit_without_a_scoped_GO_is_blocked_before_the_bank_api()
    {
        var fnbApi = new Mock<IFnbApiService>(MockBehavior.Strict);
        var service = BuildService(fnbApi, Omega777TestStack.Boundary(activateRoutes: false), requireReservation: false);

        var result = await service.SubmitPain001Async(Initiation());

        Assert.False(result.Success);
        Assert.False(result.Transmitted);
        Assert.Contains("OmegaSupreme.RouteActivation", result.Error);
        fnbApi.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task Submit_above_the_mandate_limit_is_blocked_even_with_a_scoped_GO()
    {
        var fnbApi = new Mock<IFnbApiService>(MockBehavior.Strict);
        var service = BuildService(fnbApi, Omega777TestStack.Boundary(perInstructionLimit: 1_000m), requireReservation: false);

        var result = await service.SubmitPain001Async(Initiation(amount: 1_000.01m));

        Assert.False(result.Success);
        Assert.Contains("OmegaSovereign.Mandate", result.Error);
        fnbApi.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task Authorised_submit_transmits_once_and_a_resubmission_is_not_retransmitted()
    {
        var fnbApi = new Mock<IFnbApiService>();
        fnbApi
            .Setup(api => api.SubmitCrossBorderPain001Async(It.IsAny<FnbIso20022InitiationRequest>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new FnbIso20022InitiationResult { Success = true, Transmitted = true, FnbPaymentId = "FNB-PAY-1" });
        var service = BuildService(fnbApi, Omega777TestStack.Boundary(perInstructionLimit: 1_000m), requireReservation: false);

        var first = await service.SubmitPain001Async(Initiation(amount: 1_000m));
        var again = await service.SubmitPain001Async(Initiation(amount: 1_000m));

        Assert.True(first.Success);
        Assert.True(again.Success);
        Assert.Equal("FNB-PAY-1", again.FnbPaymentId);
        fnbApi.Verify(api => api.SubmitCrossBorderPain001Async(
            It.IsAny<FnbIso20022InitiationRequest>(), It.IsAny<CancellationToken>()), Times.Once);
    }
}
