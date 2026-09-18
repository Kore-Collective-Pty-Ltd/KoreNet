using System.Net;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using CoreBanking.Connectors.Module.Abstractions;
using CoreBanking.Connectors.Module.Services;
using KORS.GoLive.Module.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KORS.GoLive.Module.Tests;

public class SystemValidationPostgresTests
{
    [Fact]
    public async Task MissingPostgresFailsOverallHealthWithoutCallingSqlServer()
    {
        var connectors = new Mock<IConnectorRegistryService>();
        connectors.Setup(service => service.CheckAllHealthAsync(It.IsAny<CancellationToken>()))
            .ReturnsAsync(new Dictionary<string, ConnectorHealthResult>());
        var signer = new Mock<ILickSigner>();
        signer.Setup(service => service.Sign(It.IsAny<string>(), It.IsAny<long>())).Returns("test-signature");
        signer.Setup(service => service.Verify(It.IsAny<string>(), It.IsAny<long>(), It.IsAny<string>())).Returns(true);
        var audit = new Mock<IAuditTrail>();
        audit.Setup(service => service.LogAsync(It.IsAny<string>(), It.IsAny<object>())).Returns(Task.CompletedTask);
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["KORENET_PG_CONNECTION_STRING"] = " "
        }).Build();
        using var handler = new HealthyHttpHandler();
        using var client = new HttpClient(handler);
        var service = new SystemValidationService(connectors.Object, signer.Object, audit.Object,
            NullLogger<SystemValidationService>.Instance, client, configuration);

        var result = await service.ValidateAllSystemsAsync();

        Assert.False(result.AllHealthy);
        Assert.DoesNotContain("SQLServer", result.Infrastructure.Keys);
        Assert.Equal("NOT_CONFIGURED", result.Infrastructure["PostgreSQL"].Status);
        Assert.Contains("PostgreSQL", result.HaltReason);
        Assert.DoesNotContain(handler.Requests, request => request.Port == 1433 || request.Host.Contains("sqlserver"));
        audit.Verify(trail => trail.LogAsync("SystemValidation", It.IsAny<object>()), Times.Once);
    }

    private sealed class HealthyHttpHandler : HttpMessageHandler
    {
        public List<Uri> Requests { get; } = new();

        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Requests.Add(request.RequestUri!);
            return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK));
        }
    }
}