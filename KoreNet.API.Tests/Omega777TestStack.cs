using System.Security.Cryptography;
using KoreNet.API.Services.Omega777;
using KoreNet.OmegaEngine.Extensions;
using KoreNet.OmegaEngine.Harmonic;
using KoreNet.OmegaEngine.Omega777;
using Microsoft.Extensions.DependencyInjection;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// The production Omega777 DI registration with test-generated signing keys
/// and an in-memory mandate. <c>activateRoutes</c> presents a signed scoped GO
/// through the real <see cref="RouteActivationService"/>.
/// </summary>
internal static class Omega777TestStack
{
    public const string Institution = "inst-kore-collective";
    public const string Signer = "signer:treasurer";
    public const string Digest = "sha256:1111111111111111111111111111111111111111111111111111111111111111";

    private sealed class FixedContext : IOutboundInstructionContext
    {
        public string? AuthenticatedInstitutionId => Institution;
        public IReadOnlyList<string> VerifiedSigners => [Signer];
    }

    public static ServiceProvider Build(bool activateRoutes, decimal perInstructionLimit = 100_000_000m)
    {
        string[] routes = [Omega777BankBoundary.FnbRoute, Omega777BankBoundary.CapitecRoute, Omega777BankBoundary.StandardBankRoute];
        var owner = new HmacSha256SealSigner(RandomNumberGenerator.GetBytes(32), "owner:platform");
        var approver = new HmacSha256SealSigner(RandomNumberGenerator.GetBytes(32), "approver:risk");
        var mandates = new InMemoryInstitutionMandateSource();
        mandates.Put(new InstitutionMandate(
            "mandate-test", Institution, MandateStatus.Active,
            DateTimeOffset.UtcNow.AddDays(-1), DateTimeOffset.UtcNow.AddDays(30),
            routes.ToHashSet(), new HashSet<string>(StringComparer.OrdinalIgnoreCase) { Omega777BankBoundary.Rail },
            new HashSet<string> { "ZAR", "EUR" }, perInstructionLimit, null, 1, new HashSet<string> { Signer }, 1));

        var provider = new ServiceCollection()
            .AddLogging()
            .AddSingleton(new ReleaseAuthorityTrust([owner], [new ReleaseApprover(approver, ["audit"])], 1))
            .AddSingleton<IInstitutionMandateSource>(mandates)
            .AddSingleton<IOutboundInstructionContext, FixedContext>()
            .AddSingleton<Omega777BankBoundary>()
            .AddOmega777ExecutionControls(o => { o.ReleaseDigest = Digest; o.Environment = "test"; })
            .BuildServiceProvider();

        if (activateRoutes)
        {
            var unsigned = new ScopedReleaseDecision(
                "go-test", ReleaseVerdict.Go, Digest, "test", routes,
                DateTimeOffset.UtcNow.AddMinutes(-1), DateTimeOffset.UtcNow.AddDays(1), null, []);
            var decision = unsigned with
            {
                OwnerAuthorisation = unsigned.SignWith(owner),
                IndependentApprovals = [unsigned.SignWith(approver)],
            };
            var activation = provider.GetRequiredService<RouteActivationService>();
            foreach (var route in routes)
            {
                var result = activation.ActivateAsync(new RouteActivationRequest(
                    route, "operator:test", ExecutionPath.Operator, "corr-activate",
                    new RouteApprovalConditions(new string('c', 64), null, ["mandate-test"]), decision))
                    .GetAwaiter().GetResult();
                Assert.True(result.Allowed, result.Reason);
            }
        }
        return provider;
    }

    public static Omega777BankBoundary Boundary(bool activateRoutes = true, decimal perInstructionLimit = 100_000_000m) =>
        Build(activateRoutes, perInstructionLimit).GetRequiredService<Omega777BankBoundary>();
}
