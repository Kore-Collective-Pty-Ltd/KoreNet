using System.Security.Cryptography;
using System.Text;
using KoreNet.API.Models;
using KoreNet.API.Services;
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

    private static FnbIso20022OrchestrationService BuildService(Mock<IFnbApiService> fnbApi) =>
        new(
            fnbApi.Object,
            new FnbIso20022AckStore(),
            Mock.Of<IISO20022OrchestratorService>(),
            Mock.Of<ITreasuryReservationService>(),
            new ConfigurationBuilder().Build(),
            NullLogger<FnbIso20022OrchestrationService>.Instance);
}
