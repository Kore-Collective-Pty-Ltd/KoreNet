using Common.Fabric.Audit;
using Common.Fabric.Logging;
using KoreNet.Messaging.Abstractions;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using MicrosoftFabric.Integration.Module.Services;
using Moq;
using Xunit;

namespace MicrosoftFabric.Integration.Module.Tests;

public sealed class MicrosoftFabricIntegrationServiceTests
{
    [Fact]
    public async Task HealthReflectsRealWorkspaceCapacityAndItems()
    {
        var client = new Mock<IMicrosoftFabricApiClient>();
        client.Setup(value => value.GetWorkspaceAsync(It.IsAny<CancellationToken>()))
            .ReturnsAsync(new FabricWorkspace("workspace", "KoreNet", "Workspace", null, "capacity", "South Africa North", "Completed"));
        client.Setup(value => value.GetCapacityAsync(It.IsAny<CancellationToken>()))
            .ReturnsAsync(new FabricCapacity("capacity", "korenetfabric01", "F2", "South Africa North", "Active"));
        client.Setup(value => value.ListItemsAsync(null, It.IsAny<CancellationToken>()))
            .ReturnsAsync([
                new FabricItem("lakehouse", "KoreNetLakehouse", "Lakehouse", null, "workspace"),
                new FabricItem("sql-endpoint", "KoreNetLakehouse", "SQLEndpoint", null, "workspace")
            ]);
        var service = CreateService(client.Object);

        var health = await service.GetHealthAsync();

        Assert.True(health.IsHealthy);
        Assert.Equal("workspace", health.WorkspaceId);
        Assert.Equal("capacity", health.CapacityId);
        Assert.Equal("Active", health.CapacityState);
        Assert.Equal(2, health.ItemCount);
        Assert.Equal(0, health.RunningPipelines);
    }

    [Fact]
    public async Task HealthFailsClosedWhenCapacityIsPaused()
    {
        var client = new Mock<IMicrosoftFabricApiClient>();
        client.Setup(value => value.GetWorkspaceAsync(It.IsAny<CancellationToken>()))
            .ReturnsAsync(new FabricWorkspace("workspace", "KoreNet", "Workspace", null, "capacity", null, "Completed"));
        client.Setup(value => value.GetCapacityAsync(It.IsAny<CancellationToken>()))
            .ReturnsAsync(new FabricCapacity("capacity", "korenetfabric01", "F2", "South Africa North", "Paused"));
        client.Setup(value => value.ListItemsAsync(null, It.IsAny<CancellationToken>()))
            .ReturnsAsync([]);
        var service = CreateService(client.Object);

        var health = await service.GetHealthAsync();

        Assert.False(health.IsHealthy);
        Assert.Contains("not Active", health.ErrorMessage);
    }

    [Fact]
    public async Task UnsupportedWriteLikeOperationIsRejected()
    {
        var service = CreateService(Mock.Of<IMicrosoftFabricApiClient>());

        var result = await service.ProcessAsync(
            new ServiceRequest("pipeline.run", new Dictionary<string, object>()));

        Assert.False(result.Success);
        Assert.Contains("Allowed read-only operations", result.Message);
    }

    private static MicrosoftFabric.Integration.Module.Services.MicrosoftFabricIntegrationService CreateService(
        IMicrosoftFabricApiClient client) =>
        new(
            Mock.Of<ILogger<MicrosoftFabric.Integration.Module.Services.MicrosoftFabricIntegrationService>>(),
            Mock.Of<IAuditTrail>(),
            Mock.Of<IStructuredLogger>(),
            client,
            CreateServiceProvider(),
            Options.Create(new MicrosoftFabricOptions
            {
                WorkspaceId = "workspace",
                CapacityId = "capacity",
                ExpectedWorkspaceName = "KoreNet",
                LakehouseId = "lakehouse",
                SqlEndpointId = "sql-endpoint"
            }));

    private static IServiceProvider CreateServiceProvider()
    {
        var provider = new Mock<IServiceProvider>();
        provider.Setup(value => value.GetService(typeof(IEventPublisher)))
            .Returns(Mock.Of<IEventPublisher>());
        return provider.Object;
    }
}