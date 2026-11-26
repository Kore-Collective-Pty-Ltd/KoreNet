using System.Net;
using System.Reflection;
using System.Text;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using FluentAssertions;
using KORS.GoLive.Module.Controllers;
using KORS.GoLive.Module.Models;
using KORS.GoLive.Module.Services;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KORS.GoLive.Module.Tests;

public sealed class GlobalEvidenceVerificationTests
{
    [Fact]
    public async Task VerifyGlobalBankDeployment_returns_ok_when_request_matches_registry_evidence()
    {
        var controller = new GoLiveSupportController(
            NullLogger<GoLiveSupportController>.Instance,
            new StubHttpClientFactory(_ => HealthResponse()),
            BuildConfiguration());

        var banks = BicDirectoryRegistry.GetAllBanks();
        var request = new GlobalBankDeploymentVerificationRequest
        {
            TotalBanks = banks.Count,
            TotalAccounts = banks.Count * 9,
            TotalVaultsPaired = banks.Count * 5,
            TotalCorridors = banks.Sum(bank => bank.Corridors.Length),
            TotalConnectors = banks.Sum(bank => bank.ConnectorTypes.Length),
            InfinityCorridorsActive = banks.Count,
            OmegaCorridorsActive = banks.Count,
            Omega777FullyActive = true
        };

        var response = await controller.VerifyGlobalBankDeployment(request);

        var ok = response.Should().BeOfType<OkObjectResult>().Subject;
        var evidence = ok.Value.Should().BeOfType<GlobalBankDeploymentEvidence>().Subject;
        evidence.IsVerified.Should().BeTrue();
        evidence.VerifiedBanks.Should().Be(request.TotalBanks);
        evidence.VerifiedAccounts.Should().Be(request.TotalAccounts);
        evidence.DependencyHealth.Values.Should().OnlyContain(healthy => healthy);
    }

    [Fact]
    public async Task VerifyGlobalOrchestration_returns_503_when_totals_do_not_match()
    {
        var controller = new GoLiveSupportController(
            NullLogger<GoLiveSupportController>.Instance,
            new StubHttpClientFactory(_ => HealthResponse()),
            BuildConfiguration());

        var request = new GlobalOrchestrationVerificationRequest
        {
            TotalOrchestrations = 37,
            VaultOrchestrations = 3,
            AccountOrchestrations = 6,
            LedgerOrchestrations = 3,
            CorridorOrchestrations = 4,
            ReconOrchestrations = 3,
            RailOrchestrations = 4,
            ConnectorOrchestrations = 3,
            TreasuryOrchestrations = 3,
            ProfileOrchestrations = 3,
            EventBusOrchestrations = 2,
            Success = true
        };

        var response = await controller.VerifyGlobalOrchestration(request);

        var result = response.Should().BeOfType<ObjectResult>().Subject;
        result.StatusCode.Should().Be(StatusCodes.Status503ServiceUnavailable);
        var evidence = result.Value.Should().BeOfType<GlobalOrchestrationEvidence>().Subject;
        evidence.IsVerified.Should().BeFalse();
        evidence.FailureReason.Should().Contain("Expected 40 orchestrations but received 37.");
    }

    [Fact]
    public async Task GlobalBankDeploymentService_throws_when_evidence_rejects_claimed_totals()
    {
        var service = new GlobalBankDeploymentService(
            new StubLickSigner(),
            new StubAuditTrail(),
            NullLogger<GlobalBankDeploymentService>.Instance,
            new HttpClient(new StubHttpMessageHandler(_ => JsonResponse(new GlobalBankDeploymentEvidence
            {
                VerificationId = "gbd-evid-1",
                IsVerified = false,
                FailureReason = "bank deployment mismatch",
                VerifiedAt = DateTime.UtcNow
            }))),
            BuildConfiguration());

        var result = new GlobalBankDeploymentResult
        {
            TotalBanks = 2,
            TotalAccounts = 18,
            TotalVaultsPaired = 10,
            TotalCorridors = 4,
            TotalConnectors = 4,
            InfinityCorridorsActive = 2,
            OmegaCorridorsActive = 2,
            Omega777FullyActive = true
        };

        var act = () => InvokePrivateAsync<GlobalBankDeploymentEvidence>(
            service,
            "VerifyDeploymentEvidenceAsync",
            result,
            CancellationToken.None);

        await act.Should().ThrowAsync<InvalidOperationException>()
            .WithMessage("*bank deployment mismatch*");
    }

    [Fact]
    public async Task GlobalEntityMergeService_throws_when_verified_evidence_does_not_reconcile()
    {
        var service = new GlobalEntityMergeService(
            new StubLickSigner(),
            new StubAuditTrail(),
            NullLogger<GlobalEntityMergeService>.Instance,
            new HttpClient(new StubHttpMessageHandler(_ => JsonResponse(new GlobalEntityMergeEvidence
            {
                VerificationId = "gem-evid-1",
                IsVerified = true,
                VerifiedAccountsMerged = 999,
                VerifiedVaultsMerged = 10,
                VerifiedCorridorsMerged = 4,
                VerifiedConnectorsMerged = 4,
                VerifiedUetrRailsMerged = 4,
                VerifiedUvRailsMerged = 4,
                VerifiedLedgerRailsMerged = 4,
                AllEntitiesSynced = true,
                Omega777Synced = true,
                VerifiedAt = DateTime.UtcNow
            }))),
            BuildConfiguration());

        var result = new GlobalEntityMergeResult
        {
            AccountsMerged = 18,
            VaultsMerged = 10,
            CorridorsMerged = 4,
            ConnectorsMerged = 4,
            UetrRailsMerged = 4,
            UvRailsMerged = 4,
            LedgerRailsMerged = 4,
            AllEntitiesSynced = true,
            Omega777Synced = true
        };

        var act = () => InvokePrivateAsync<GlobalEntityMergeEvidence>(
            service,
            "VerifyEntityMergeEvidenceAsync",
            result,
            CancellationToken.None);

        await act.Should().ThrowAsync<InvalidOperationException>()
            .WithMessage("*does not reconcile*");
    }

    [Fact]
    public async Task GlobalOrchestrationService_returns_evidence_when_verification_matches()
    {
        var service = new GlobalOrchestrationService(
            new StubLickSigner(),
            new StubAuditTrail(),
            NullLogger<GlobalOrchestrationService>.Instance,
            new HttpClient(new StubHttpMessageHandler(_ => JsonResponse(new GlobalOrchestrationEvidence
            {
                VerificationId = "orch-evid-1",
                IsVerified = true,
                VerifiedTotalOrchestrations = 38,
                VerifiedVaultOrchestrations = 3,
                VerifiedAccountOrchestrations = 6,
                VerifiedLedgerOrchestrations = 3,
                VerifiedCorridorOrchestrations = 4,
                VerifiedReconOrchestrations = 3,
                VerifiedRailOrchestrations = 4,
                VerifiedConnectorOrchestrations = 3,
                VerifiedTreasuryOrchestrations = 3,
                VerifiedProfileOrchestrations = 3,
                VerifiedEventBusOrchestrations = 2,
                Success = true,
                VerifiedAt = DateTime.UtcNow
            }))),
            BuildConfiguration());

        var result = new OrchestrationRunResult
        {
            TotalOrchestrations = 38,
            VaultOrchestrations = 3,
            AccountOrchestrations = 6,
            LedgerOrchestrations = 3,
            CorridorOrchestrations = 4,
            ReconOrchestrations = 3,
            RailOrchestrations = 4,
            ConnectorOrchestrations = 3,
            TreasuryOrchestrations = 3,
            ProfileOrchestrations = 3,
            EventBusOrchestrations = 2,
            Success = true
        };

        var evidence = await InvokePrivateAsync<GlobalOrchestrationEvidence>(
            service,
            "VerifyOrchestrationEvidenceAsync",
            result,
            CancellationToken.None);

        evidence.IsVerified.Should().BeTrue();
        evidence.VerifiedTotalOrchestrations.Should().Be(result.TotalOrchestrations);
    }

    private static IConfiguration BuildConfiguration() =>
        new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["GoLiveEndpoints:KoreOrchestrator"] = "https://orchestrator.test",
                ["KORENET_API_URL"] = "https://korenet.test",
                ["SENTINEL_ENGINE_URL"] = "https://sentinel.test",
                ["VAULT_SERVICES_URL"] = "https://vault.test",
                ["AUDIT_PIPELINE_URL"] = "https://audit.test"
            })
            .Build();

    private static HttpResponseMessage HealthResponse() =>
        new(HttpStatusCode.OK)
        {
            Content = new StringContent("OK", Encoding.UTF8, "text/plain")
        };

    private static HttpResponseMessage JsonResponse<T>(T value) =>
        new(HttpStatusCode.OK)
        {
            Content = new StringContent(
                System.Text.Json.JsonSerializer.Serialize(value),
                Encoding.UTF8,
                "application/json")
        };

    private static async Task<T> InvokePrivateAsync<T>(object instance, string methodName, params object[] args)
    {
        var method = instance.GetType().GetMethod(methodName, BindingFlags.Instance | BindingFlags.NonPublic);
        method.Should().NotBeNull($"Expected private method {methodName} to exist.");

        var task = method!.Invoke(instance, args).Should().BeAssignableTo<Task<T>>().Subject;
        return await task;
    }

    private sealed class StubHttpClientFactory : IHttpClientFactory
    {
        private readonly Func<HttpRequestMessage, HttpResponseMessage> _responseFactory;

        public StubHttpClientFactory(Func<HttpRequestMessage, HttpResponseMessage> responseFactory)
        {
            _responseFactory = responseFactory;
        }

        public HttpClient CreateClient(string name) => new(new StubHttpMessageHandler(_responseFactory), false);
    }

    private sealed class StubHttpMessageHandler : HttpMessageHandler
    {
        private readonly Func<HttpRequestMessage, HttpResponseMessage> _responseFactory;

        public StubHttpMessageHandler(Func<HttpRequestMessage, HttpResponseMessage> responseFactory)
        {
            _responseFactory = responseFactory;
        }

        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            return Task.FromResult(_responseFactory(request));
        }
    }

    private sealed class StubLickSigner : ILickSigner
    {
        public string Sign(string body, long ts) => $"sig-{ts}";
        public bool Verify(string body, long ts, string hexSignature) => true;
    }

    private sealed class StubAuditTrail : IAuditTrail
    {
        public Task LogAsync(string action, object data) => Task.CompletedTask;
        public Task LogAsync(AuditEntry entry) => Task.CompletedTask;
        public Task LogSecurityEventAsync(string eventType, string userId, object details) => Task.CompletedTask;
        public Task LogVaultOperationAsync(string vaultId, string operation, object details) => Task.CompletedTask;
        public Task LogComplianceEventAsync(string complianceType, object data) => Task.CompletedTask;
    }
}