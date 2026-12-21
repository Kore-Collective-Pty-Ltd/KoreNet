using Common.Fabric.Audit;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KORS.GoLive.Module.Tests;

public sealed class OmegaIntegrationStatusTests
{
    [Fact]
    public async Task Unprobed_module_does_not_report_health_or_active_integrations()
    {
        var service = new CrossModuleIntegrationService(NullLogger<CrossModuleIntegrationService>.Instance, Mock.Of<IAuditTrail>());
        var result = await service.GetModuleHealthAsync("fixture-module");
        Assert.False(result.IsHealthy);
        Assert.Empty(result.ActiveIntegrations);
        Assert.Equal("NOT_VERIFIED", result.Metadata["status"]);
    }

    private static OmegaOmegaPrimeInfinityService Service(ICrossModuleIntegrationService modules) => new(
        NullLogger<OmegaOmegaPrimeInfinityService>.Instance, Mock.Of<IAuditTrail>(), Mock.Of<IKoreIdService>(),
        Mock.Of<IUniversalLickService>(), Mock.Of<IKorePassportService>(), Mock.Of<IElectronicSovereignCloudsService>(),
        modules, Mock.Of<IQuestOrchestrationBridge>());

    [Fact]
    public async Task Health_observations_do_not_prove_unobserved_capabilities()
    {
        var modules = new Mock<ICrossModuleIntegrationService>();
        modules.Setup(value => value.GetModuleHealthAsync(It.IsAny<string>()))
            .ReturnsAsync((string name) => new CrossModuleHealthStatus { ModuleName = name, IsHealthy = true });
        var result = await Service(modules.Object).GetIntegrationStatusAsync();
        Assert.True(result.IsOperational);
        Assert.NotEmpty(result.ModuleStatuses!);
        Assert.Equal(0, result.PassportIntegratedModules);
        Assert.Equal(0, result.SovereigntyValidatedModules);
        Assert.Equal(0, result.CrossModuleSyncedModules);
        Assert.All(result.ModuleStatuses!, status =>
        {
            Assert.False(status.PassportIntegrated);
            Assert.False(status.SovereigntyValidated);
            Assert.False(status.CrossModuleSynced);
        });
        Assert.All(typeof(OmegaCapabilities).GetProperties().Where(property => property.PropertyType == typeof(bool)),
            property => Assert.False((bool)property.GetValue(result.Capabilities)!));
    }

    [Fact]
    public async Task Pending_health_provider_does_not_block_caller_cancellation()
    {
        using var caller = new CancellationTokenSource();
        var pending = new TaskCompletionSource<CrossModuleHealthStatus>(TaskCreationOptions.RunContinuationsAsynchronously);
        var modules = new Mock<ICrossModuleIntegrationService>();
        modules.Setup(value => value.GetModuleHealthAsync(It.IsAny<string>())).Returns(pending.Task);
        var operation = Service(modules.Object).GetIntegrationStatusAsync(caller.Token);
        caller.Cancel();
        try
        {
            var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(() => operation.WaitAsync(TimeSpan.FromSeconds(2)));
            Assert.Equal(caller.Token, error.CancellationToken);
        }
        finally { pending.TrySetResult(new CrossModuleHealthStatus()); }
    }
}