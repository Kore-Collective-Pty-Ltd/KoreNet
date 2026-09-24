using System.Net;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using KoreNet.Messaging.Abstractions;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using MicrosoftFabric.Integration.Module.Services;
using Moq;
using Xunit;

namespace MicrosoftFabric.Integration.Module.Tests;

public sealed class IntegrationDiagnosticsServiceTests
{
    [Fact]
    public async Task MissingRequiredPaymentTrunkReturnsNotReady()
    {
        var options = Options.Create(new IntegrationDependencyOptions
        {
            Payments = new Dictionary<string, IntegrationDependency>
            {
                ["coinbase"] = new() { Required = true }
            }
        });
        var service = new IntegrationDiagnosticsService(
            new StaticHttpClientFactory(new HttpClient(new StatusHandler(HttpStatusCode.OK))),
            CreateFabricService(),
            options);

        var result = await service.DiagnoseAsync("payments");

        Assert.False(result.Ready);
        Assert.Equal("NOT_READY", result.Status);
        Assert.Equal("MISSING", Assert.Single(result.Dependencies).Status);
    }

    [Fact]
    public async Task AvailableDependencyAndFabricSnapshotReturnReady()
    {
        var options = Options.Create(new IntegrationDependencyOptions
        {
            Dlt = new Dictionary<string, IntegrationDependency>
            {
                ["ull"] = new()
                {
                    Endpoint = "http://ull.default.svc.cluster.local/",
                    Required = true
                }
            }
        });
        var service = new IntegrationDiagnosticsService(
            new StaticHttpClientFactory(new HttpClient(new StatusHandler(HttpStatusCode.OK))),
            CreateFabricService(),
            options);

        var result = await service.DiagnoseAsync("dlt");

        Assert.True(result.Ready);
        Assert.Equal("READY", result.Status);
        var dependency = Assert.Single(result.Dependencies);
        Assert.Equal("AVAILABLE", dependency.Status);
        Assert.Equal(200, dependency.HttpStatus);
    }

    private static IMicrosoftFabricIntegrationService CreateFabricService()
    {
        var client = new Mock<IMicrosoftFabricApiClient>();
        client.Setup(value => value.GetWorkspaceAsync(It.IsAny<CancellationToken>()))
            .ReturnsAsync(new FabricWorkspace("workspace", "KoreNet", "Workspace", null, "capacity", "South Africa North", "Completed"));
        client.Setup(value => value.GetCapacityAsync(It.IsAny<CancellationToken>()))
            .ReturnsAsync(new FabricCapacity("capacity", "korenetfabric01", "F2", "South Africa North", "Active"));
        client.Setup(value => value.ListItemsAsync(null, It.IsAny<CancellationToken>()))
            .ReturnsAsync([
                new FabricItem("lakehouse", "KoreNetLakehouse", "Lakehouse", null, "workspace"),
                new FabricItem("sql", "KoreNetLakehouse", "SQLEndpoint", null, "workspace")
            ]);
        return new MicrosoftFabric.Integration.Module.Services.MicrosoftFabricIntegrationService(
            Mock.Of<ILogger<MicrosoftFabric.Integration.Module.Services.MicrosoftFabricIntegrationService>>(),
            Mock.Of<IAuditTrail>(),
            Mock.Of<IStructuredLogger>(),
            client.Object,
            CreateServiceProvider(),
            Options.Create(new MicrosoftFabricOptions
            {
                WorkspaceId = "workspace",
                CapacityId = "capacity",
                ExpectedWorkspaceName = "KoreNet",
                LakehouseId = "lakehouse",
                SqlEndpointId = "sql"
            }));
    }

    private static IServiceProvider CreateServiceProvider()
    {
        var provider = new Mock<IServiceProvider>();
        provider.Setup(value => value.GetService(typeof(IEventPublisher)))
            .Returns(Mock.Of<IEventPublisher>());
        return provider.Object;
    }

    private sealed class StaticHttpClientFactory(HttpClient client) : IHttpClientFactory
    {
        public HttpClient CreateClient(string name) => client;
    }

    private sealed class StatusHandler(HttpStatusCode statusCode) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken) =>
            Task.FromResult(new HttpResponseMessage(statusCode));
    }
}