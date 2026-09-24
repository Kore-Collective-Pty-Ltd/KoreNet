using System.Text.Json;
using CoreBanking.Connectors.Module.Abstractions;
using CoreBanking.Connectors.Module.Controllers;
using CoreBanking.Connectors.Module.Services;
using Microsoft.AspNetCore.Mvc;
using Moq;
using Xunit;

namespace KORS.GoLive.Module.Tests;

public class ConnectorRegistryHealthTests
{
    [Fact]
    public async Task EmptyRegistryReturnsExactSanitizedUnavailableResponse()
    {
        using var cancellation = new CancellationTokenSource();
        var registry = new Mock<IConnectorRegistryService>(MockBehavior.Strict);
        registry.Setup(service => service.CheckAllHealthAsync(cancellation.Token))
            .ReturnsAsync(new Dictionary<string, ConnectorHealthResult>());
        var controller = new ConnectorController(registry.Object);

        var response = await controller.CheckAllHealth(cancellation.Token);

        var result = Assert.IsType<ObjectResult>(response);
        Assert.Equal(503, result.StatusCode);
        Assert.Equal("{\"isHealthy\":false,\"code\":\"NO_CONFIGURED_CONNECTORS\"}",
            JsonSerializer.Serialize(result.Value));
        registry.Verify(service => service.CheckAllHealthAsync(cancellation.Token), Times.Once);
        registry.VerifyNoOtherCalls();
    }

    [Theory]
    [InlineData(true, true, 200)]
    [InlineData(false, false, 503)]
    [InlineData(true, false, 503)]
    [InlineData(false, true, 503)]
    public async Task NonEmptyRegistryPreservesExactResponse(
        bool firstHealthy, bool secondHealthy, int expectedStatusCode)
    {
        using var cancellation = new CancellationTokenSource();
        var timestamp = new DateTime(2026, 9, 13, 0, 0, 0, DateTimeKind.Utc);
        var results = new Dictionary<string, ConnectorHealthResult>
        {
            ["connector-first"] = new(firstHealthy, "connector-first", "First", "1.0", timestamp,
                ErrorMessage: firstHealthy ? null : "Unavailable"),
            ["connector-second"] = new(secondHealthy, "connector-second", "Second", "1.0", timestamp,
                ErrorMessage: secondHealthy ? null : "Unavailable")
        };
        var registry = new Mock<IConnectorRegistryService>(MockBehavior.Strict);
        registry.Setup(service => service.CheckAllHealthAsync(cancellation.Token)).ReturnsAsync(results);
        var controller = new ConnectorController(registry.Object);

        var response = await controller.CheckAllHealth(cancellation.Token);

        var result = expectedStatusCode == 200
            ? Assert.IsType<OkObjectResult>(response)
            : Assert.IsType<ObjectResult>(response);
        Assert.Equal(expectedStatusCode, result.StatusCode);
        Assert.Same(results, result.Value);
        registry.Verify(service => service.CheckAllHealthAsync(cancellation.Token), Times.Once);
        registry.VerifyNoOtherCalls();
    }
}