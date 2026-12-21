using System.Text.Json;
using KMA.Module.Controllers;
using KMA.Module.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KMA.Module.Tests;

public class KMACardsOmniversalIntegrationControllerSmokeTests
{
    private readonly Mock<IKMACardsOmniversalIntegrationOrchestrator> _orchestrator = new();

    [Fact]
    public async Task Execute5xParallel80_UsesDefaultOmniversalConfiguration()
    {
        KMACardsIntegrationRequest? captured = null;
        _orchestrator
            .Setup(service => service.ExecuteOmniversalIntegrationAsync(It.IsAny<KMACardsIntegrationRequest>(), It.IsAny<CancellationToken>()))
            .Callback<KMACardsIntegrationRequest, CancellationToken>((request, _) => captured = request)
            .ReturnsAsync(new KMACardsIntegrationResult { Success = true, ParallelConcurrency = 80, ExecutionRounds = 5 });

        var controller = new KMACardsOmniversalIntegrationController(
            NullLogger<KMACardsOmniversalIntegrationController>.Instance,
            _orchestrator.Object);

        var result = await controller.Execute5xParallel80(null, CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result.Result);
        Assert.IsType<KMACardsIntegrationResult>(ok.Value);
        Assert.NotNull(captured);
        Assert.Equal(80, captured!.ParallelConcurrency);
        Assert.Equal(5, captured.ExecutionRounds);
        Assert.True(captured.IncludeKMA);
        Assert.True(captured.IncludeCards);
        Assert.True(captured.IncludeCompliance);
    }

    [Fact]
    public async Task GetEcosystemStatus_ReturnsOrchestratorSnapshot()
    {
        _orchestrator
            .Setup(service => service.GetEcosystemStatusAsync(It.IsAny<CancellationToken>()))
            .ReturnsAsync(new KMACardsEcosystemStatus
            {
                IsOperational = true,
                ModuleCount = 120,
                DefaultParallelConcurrency = 80
            });

        var controller = new KMACardsOmniversalIntegrationController(
            NullLogger<KMACardsOmniversalIntegrationController>.Instance,
            _orchestrator.Object);

        var result = await controller.GetEcosystemStatus(CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result.Result);
        var payload = Assert.IsType<KMACardsEcosystemStatus>(ok.Value);
        Assert.True(payload.IsOperational);
        Assert.Equal(120, payload.ModuleCount);
        Assert.Equal(80, payload.DefaultParallelConcurrency);
    }

    [Fact]
    public void GetHealth_ReturnsOperationalMetadata()
    {
        var controller = new KMACardsOmniversalIntegrationController(
            NullLogger<KMACardsOmniversalIntegrationController>.Instance,
            _orchestrator.Object);

        var result = controller.GetHealth();

        var ok = Assert.IsType<OkObjectResult>(result.Result);
        var payload = JsonSerializer.SerializeToElement(ok.Value, ok.Value?.GetType() ?? typeof(object));
        Assert.Equal("operational", payload.GetProperty("status").GetString());
        Assert.Equal(80, payload.GetProperty("defaultParallelConcurrency").GetInt32());
        Assert.Equal(5, payload.GetProperty("defaultExecutionRounds").GetInt32());
    }
}