using KoreNet.API.Services.Omega777;
using KoreNet.OmegaEngine.Omega777;
using Microsoft.Extensions.Logging.Abstractions;

namespace KoreNet.API.Tests;

/// <summary>
/// Test factory for <see cref="Omega777BankBoundary"/> — activates all H2H
/// routes with release trust by default; pass <c>activateRoutes: false</c> to
/// exercise the OmegaSupreme route-scope block, or
/// <c>perInstructionLimit</c> to exercise the OmegaSovereign mandate limit.
/// </summary>
public static class Omega777TestStack
{
    public static Omega777BankBoundary Boundary(
        bool activateRoutes = true,
        decimal? perInstructionLimit = null)
    {
        var options = new Omega777ExecutionControlsOptions
        {
            ReleaseDigest = "test-release-digest",
            Environment = "test",
        };
        if (activateRoutes)
        {
            options.ActivatedRoutes.Add(Omega777BankBoundary.FnbRoute);
            options.ActivatedRoutes.Add(Omega777BankBoundary.StandardBankRoute);
            options.ActivatedRoutes.Add(Omega777BankBoundary.CapitecRoute);
        }

        return new Omega777BankBoundary(
            options,
            new InMemoryInstructionJournal(),
            new LimitMandateSource(perInstructionLimit),
            new StaticOutboundInstructionContext(),
            NullLogger<Omega777BankBoundary>.Instance);
    }

    private sealed class StaticOutboundInstructionContext : IOutboundInstructionContext
    {
        public string? CallerId => "omega777-test-stack";
    }
}
