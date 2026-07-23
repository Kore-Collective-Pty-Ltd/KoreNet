using System.Net;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using Common.Fabric.Security;
using Common.Fabric.SettlementTruth;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Moq;
using Xunit;

namespace Common.Fabric.Tests.Services;

public sealed class KipResyncOrchestratorTests
{
    [Fact]
    public async Task ResyncPayment_VerifierRejectsLick_FailsClosed()
    {
        var orchestrator = CreateOrchestrator(new DelegateHandler((_, _) =>
            Task.FromResult(new HttpResponseMessage(HttpStatusCode.Unauthorized))));

        var result = await orchestrator.ResyncPaymentAsync(Request());

        Assert.False(result.Success);
        Assert.Equal("LICK authentication failed", result.ErrorMessage);
        Assert.NotNull(result.LickAuthentication);
        Assert.False(result.LickAuthentication.AllVariantsAuthenticated);
    }

    [Fact]
    public async Task ResyncPayment_UvTransportFailure_FailsClosed()
    {
        var orchestrator = CreateOrchestrator(new DelegateHandler((request, _) =>
        {
            if (request.RequestUri?.AbsolutePath.EndsWith("/api/v1/uv/activate", StringComparison.Ordinal) == true)
                throw new HttpRequestException("UV service unavailable");
            return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK));
        }));

        var result = await orchestrator.ResyncPaymentAsync(Request());

        Assert.False(result.Success);
        Assert.Equal("UV activation failed", result.ErrorMessage);
        Assert.NotNull(result.UvActivation);
        Assert.False(result.UvActivation.AllVariantsActivated);
    }

    private static KipResyncOrchestrator CreateOrchestrator(HttpMessageHandler handler)
    {
        var signer = new Mock<ILickSigner>();
        signer.Setup(service => service.Sign(It.IsAny<string>(), It.IsAny<long>()))
            .Returns("verified-test-signature");
        return new KipResyncOrchestrator(
            Mock.Of<ILogger<KipResyncOrchestrator>>(),
            Mock.Of<IAuditTrail>(),
            signer.Object,
            Mock.Of<IMessageBus>(),
            new HttpClient(handler),
            Options.Create(new KipResyncConfig
            {
                ArtifactServiceEndpoint = "https://artifacts.test",
                LedgerServiceEndpoint = "https://ledger.test",
                PdfServiceEndpoint = "https://pdf.test"
            }));
    }

    private static KipResyncRequest Request() => new()
    {
        KoreId = "KID-1",
        Uetr = "11111111-1111-1111-1111-111111111111",
        Amount = 125.50m,
        Currency = "USD"
    };

    private sealed class DelegateHandler(
        Func<HttpRequestMessage, CancellationToken, Task<HttpResponseMessage>> handler) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken) => handler(request, cancellationToken);
    }
}