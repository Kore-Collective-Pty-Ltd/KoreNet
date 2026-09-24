using Common.Fabric.Audit;
using KoreNet.API.Services.Ecb;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class EcbRegulatoryServiceTests
{
    [Fact]
    public void SecretNames_IsolateProductionAndSandbox()
    {
        var production = EcbCredentialNames.SecretNames(EcbEnvironment.Production);
        var sandbox = EcbCredentialNames.SecretNames(EcbEnvironment.Sandbox);

        Assert.Empty(production.Intersect(sandbox, StringComparer.Ordinal));
        Assert.All(production, name => Assert.StartsWith("ECB-", name, StringComparison.Ordinal));
        Assert.All(sandbox, name => Assert.StartsWith("ECB-SANDBOX-", name, StringComparison.Ordinal));
    }

    [Fact]
    public async Task Submit_WhenDisabled_DoesNotCallExternalApi()
    {
        var service = new EcbRegulatoryService(
            new HttpClient(new FailIfCalledHandler()),
            new ConfigurationBuilder().AddInMemoryCollection().Build(),
            new StaticCredentialProvider(),
            new NullAuditTrail(),
            NullLogger<EcbRegulatoryService>.Instance);

        var result = await service.SubmitAsync(new EcbRegulatorySubmissionRequest
        {
            ReportType = "TARGET2_CORRIDOR_OVERSIGHT",
            PeriodStartUtc = DateTime.UtcNow.AddHours(-1),
            PeriodEndUtc = DateTime.UtcNow,
            EvidenceSha256 = new string('a', 64),
            EvidenceUri = "https://evidence.korenet.cloud/report.json",
            PayloadJson = "{}",
            Environment = "sandbox",
        });

        Assert.False(result.Success);
        Assert.False(result.Transmitted);
        Assert.Contains("disabled", result.Error, StringComparison.OrdinalIgnoreCase);
    }

    [Fact]
    public async Task Status_DoesNotActivateFoundingPartnerClaimWithoutAgreement()
    {
        var service = new EcbRegulatoryService(
            new HttpClient(new FailIfCalledHandler()),
            new ConfigurationBuilder().AddInMemoryCollection().Build(),
            new StaticCredentialProvider(),
            new NullAuditTrail(),
            NullLogger<EcbRegulatoryService>.Instance);

        var status = await service.GetCredentialStatusAsync();

        Assert.False(status.FoundingPartnerClaimActive);
        Assert.Equal("PROPOSED_COLLABORATION_COUNTERPARTY", status.RelationshipStatus);
    }

    private sealed class StaticCredentialProvider : IEcbCredentialProvider
    {
        public Task<EcbCredentialSnapshot> GetAsync(EcbEnvironment environment, CancellationToken cancellationToken = default) =>
            Task.FromResult(new EcbCredentialSnapshot(
                "client", "secret", "key", "https://api.example.invalid",
                "https://auth.example.invalid/token", "reports"));

        public Task<string[]> StoreAsync(EcbEnvironment environment, EcbCredentialStoreRequest request, CancellationToken cancellationToken = default) =>
            throw new NotSupportedException();

        public void Invalidate(EcbEnvironment environment)
        {
        }
    }

    private sealed class FailIfCalledHandler : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken) =>
            throw new Xunit.Sdk.XunitException("External HTTP must not be called while submission is disabled.");
    }

    private sealed class NullAuditTrail : IAuditTrail
    {
        public Task LogAsync(string action, object data) => Task.CompletedTask;
        public Task LogAsync(AuditEntry entry) => Task.CompletedTask;
    }
}
