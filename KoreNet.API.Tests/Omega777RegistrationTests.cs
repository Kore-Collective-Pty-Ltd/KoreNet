using KoreNet.API.Controllers;
using KoreNet.API.Services.Omega777;
using KoreNet.OmegaEngine.Extensions;
using KoreNet.OmegaEngine.Omega777;
using Microsoft.Extensions.DependencyInjection;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class Omega777RegistrationTests
{
    private sealed class AuthenticatedContext : IOutboundInstructionContext
    {
        public string? AuthenticatedInstitutionId => Omega777TestStack.Institution;
        public IReadOnlyList<string> VerifiedSigners => [Omega777TestStack.Signer];
    }

    [Fact]
    public async Task Default_registration_resolves_the_control_surface_and_blocks_every_transmission()
    {
        var services = new ServiceCollection()
            .AddLogging()
            .AddOmega777ExecutionControls()
            .AddScoped<IOutboundInstructionContext, AuthenticatedContext>()
            .AddScoped<Omega777BankBoundary>()
            .AddTransient<Omega777Controller>();
        await using var provider = services.BuildServiceProvider(new ServiceProviderOptions
        {
            ValidateOnBuild = true,
            ValidateScopes = true,
        });
        await using var scope = provider.CreateAsyncScope();

        Assert.NotNull(scope.ServiceProvider.GetRequiredService<Omega777Controller>());
        var boundary = scope.ServiceProvider.GetRequiredService<Omega777BankBoundary>();
        var transmitted = false;

        var result = await boundary.DispatchAsync(
            boundary.Build(Omega777BankBoundary.FnbRoute, "4d36e96e-e325-4a2a-8d20-1f27a51bb951", "corr",
                100m, "ZAR", "62000000001", ExecutionPath.Api),
            _ => { transmitted = true; return Task.FromResult(BankTransmissionResult.Accept("never")); },
            CancellationToken.None);

        Assert.Equal(DispatchOutcome.Blocked, result.Outcome);
        Assert.Equal(Omega777Controls.SupremeRouteActivation, result.FailedControl!.Control);
        Assert.False(transmitted);
    }
}
