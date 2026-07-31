using Common.Fabric.Audit;
using Common.Fabric.Services;
using KoreNet.API.Controllers;
using KoreNet.API.Services;
using KoreVault.Master.Models;
using KoreVault.Master.Services;
using Microsoft.AspNetCore.Mvc.Routing;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;
using MasterComplianceCheckResult = KoreVault.Master.Models.ComplianceCheckResult;
using MasterComplianceRequest = KoreVault.Master.Models.ComplianceRequest;

namespace KoreNet.API.Tests;

public sealed class ComplianceDigestServiceTests
{
    [Fact]
    public async Task Generate_WithEmptyMappings_ReturnsEmptyTruthfulDigest()
    {
        var master = new FakeMasterService();
        var service = CreateService(new Dictionary<string, VaultConfigEntry>(), master);

        var digest = await service.GenerateComplianceDigestAsync();

        Assert.Empty(digest.VaultEntries);
        Assert.Equal(0, digest.ComplianceSummary.AverageComplianceScore);
        Assert.Equal("READ_ONLY_CONFIGURATION_AUDIT", digest.SystemStatus);
        Assert.Equal("NOT_CONFIGURED", digest.MasterVaultId);
        Assert.Equal("UNAVAILABLE_READ_ONLY", digest.MasterVaultBalance);
        Assert.Equal(0, master.SystemStatusCalls);
        Assert.Equal(0, master.ValidationCalls);
    }

    [Fact]
    public async Task Generate_WithConfiguredSwift_ReportsUnverifiedPairingAndPendingSummary()
    {
        var master = new FakeMasterService
        {
            ComplianceResult = CompliantResult()
        };
        var mappings = new Dictionary<string, VaultConfigEntry>
        {
            ["FNB"] = new()
            {
                VaultName = "FNB",
                Status = "EXPECTED_ACTIVE",
                LocalIds = new[] { "CONFIGURED-LOCAL-ID" }
            }
        };
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["KoreVault:MasterVaultId"] = "configured-master"
            })
            .Build();
        var service = CreateService(mappings, master, configuration: configuration);

        var digest = await service.GenerateComplianceDigestAsync();
        var pairing = await service.GetBankPairingStatusAsync("FNB");

        var entry = Assert.Single(digest.VaultEntries);
        Assert.Equal("CONFIGURED_UNVERIFIED", pairing.Status);
        Assert.False(pairing.IsPaired);
        Assert.Equal("PENDING_BANK_VERIFICATION", entry.ActualStatus);
        Assert.Empty(entry.KoreId);
        Assert.True(string.IsNullOrEmpty(entry.BankPairingId));
        Assert.Equal(new[] { "CONFIGURED-LOCAL-ID" }, entry.LocalIds);
        Assert.Equal(0, digest.ComplianceSummary.SyncedVaults);
        Assert.Equal(1, digest.ComplianceSummary.PendingBankVerification);
        Assert.Equal(1, digest.ComplianceSummary.PendingBankId);
        Assert.Equal("configured-master", digest.MasterVaultId);
        Assert.Equal("UNAVAILABLE_READ_ONLY", digest.MasterVaultBalance);
        Assert.Equal("COMPLIANCE-DIGEST-POLICY-PROBE", master.LastRequest?.TransactionId);
        Assert.Equal(0, master.LastRequest?.Amount);
    }

    [Fact]
    public async Task Generate_WhenComplianceEvaluatorThrows_FailsClosedAndAudits()
    {
        var audit = new FakeAuditTrail();
        var master = new FakeMasterService
        {
            ValidationException = new InvalidOperationException("validator unavailable")
        };
        var service = CreateService(
            new Dictionary<string, VaultConfigEntry>
            {
                ["FNB"] = new() { VaultName = "FNB", Status = "EXPECTED_ACTIVE" }
            },
            master,
            audit);

        var digest = await service.GenerateComplianceDigestAsync();

        var entry = Assert.Single(digest.VaultEntries);
        Assert.Equal("COMPLIANCE_FAILED", entry.ActualStatus);
        Assert.Equal(0, entry.ComplianceScore);
        Assert.Contains("POLICY_EVALUATION_ERROR", (await service.GetVaultComplianceStatusAsync("FNB")).ValidationResults);
        Assert.Contains("ComplianceDigestPolicyEvaluationFailed", audit.Actions);
    }

    [Fact]
    public async Task UnknownVault_IsExplicitAndDoesNotRunPolicyEvaluation()
    {
        var master = new FakeMasterService();
        var audit = new FakeAuditTrail();
        var service = CreateService(new Dictionary<string, VaultConfigEntry>(), master, audit);

        var compliance = await service.GetVaultComplianceStatusAsync("missing");
        var pairing = await service.GetBankPairingStatusAsync("missing");

        Assert.False(compliance.IsCompliant);
        Assert.Equal("missing", compliance.KoreId);
        Assert.Contains("UNKNOWN_VAULT", compliance.ValidationResults);
        Assert.Equal("UNKNOWN_VAULT", pairing.Status);
        Assert.False(pairing.IsPaired);
        Assert.Equal(0, master.ValidationCalls);
        Assert.Contains("ComplianceDigestUnknownVault", audit.Actions);
    }

    [Fact]
    public void Service_IsConstructibleFromDependencyInjection()
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddSingleton<IConfiguration>(new ConfigurationBuilder().Build());
        services.AddSingleton<IAuditTrail, FakeAuditTrail>();
        services.AddSingleton<IConfigMapVaultService>(new FakeConfigMapVaultService(new()));
        services.AddSingleton<IKoreVaultMasterService, FakeMasterService>();
        services.AddScoped<IComplianceDigestService, ComplianceDigestService>();

        using var provider = services.BuildServiceProvider();
        using var scope = provider.CreateScope();

        Assert.IsType<ComplianceDigestService>(scope.ServiceProvider.GetRequiredService<IComplianceDigestService>());
    }

    [Fact]
    public void ProductionRegistration_UsesScopedComplianceDigestService()
    {
        var repositoryRoot = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "..", "..", "..", ".."));
        var programSource = File.ReadAllText(Path.Combine(repositoryRoot, "KoreNet.API", "Program.cs"));
        Assert.Contains(
            "AddScoped<KoreNet.API.Services.IComplianceDigestService, KoreNet.API.Services.ComplianceDigestService>()",
            programSource,
            StringComparison.Ordinal);
    }

    private static ComplianceDigestService CreateService(
        Dictionary<string, VaultConfigEntry> mappings,
        FakeMasterService master,
        FakeAuditTrail? audit = null,
        IConfiguration? configuration = null)
    {
        return new ComplianceDigestService(
            NullLogger<ComplianceDigestService>.Instance,
            audit ?? new FakeAuditTrail(),
            master,
            new FakeConfigMapVaultService(mappings),
            configuration ?? new ConfigurationBuilder().Build());
    }

    private static ComplianceValidationResult CompliantResult() => new()
    {
        IsCompliant = true,
        ComplianceScore = 0.98,
        ValidationResults = new List<MasterComplianceCheckResult>
        {
            new() { CheckType = "CONFIGURATION_POLICY", IsCompliant = true, Score = 0.98 }
        }
    };
}

public sealed class ComplianceDigestControllerTests
{
    [Fact]
    public void Controller_PreservesRoutesAndConstructorDependencies()
    {
        var expectedRoutes = new[]
        {
            "cross-integration/status",
            "cross-integration/sync",
            "export",
            "generate",
            "gfo/execute",
            "health",
            "lick/authenticate",
            "metrics",
            "orchestrator/execute",
            "payment/cross-integration/status",
            "readiness",
            "summary",
            "uv/visibility",
            "vault/{vaultName}/status"
        };

        var routes = typeof(ComplianceDigestController)
            .GetMethods()
            .SelectMany(method => method.GetCustomAttributes(typeof(HttpMethodAttribute), inherit: true))
            .Cast<HttpMethodAttribute>()
            .Select(attribute => attribute.Template)
            .OrderBy(template => template)
            .ToArray();

        Assert.Equal(expectedRoutes, routes);

        var constructor = Assert.Single(typeof(ComplianceDigestController).GetConstructors());
        var parameterTypes = constructor.GetParameters().Select(parameter => parameter.ParameterType).ToArray();
        Assert.Contains(typeof(ILogger<ComplianceDigestController>), parameterTypes);
        Assert.Contains(typeof(IComplianceDigestService), parameterTypes);
        Assert.Contains(typeof(IAuditTrail), parameterTypes);
        Assert.Contains(typeof(IUniversalLickService), parameterTypes);
        Assert.Contains(typeof(IUniversalVisibilityService), parameterTypes);
    }
}

internal sealed class FakeConfigMapVaultService : IConfigMapVaultService
{
    private readonly Dictionary<string, VaultConfigEntry> _mappings;

    public FakeConfigMapVaultService(Dictionary<string, VaultConfigEntry> mappings)
    {
        _mappings = mappings;
    }

    public Task<Dictionary<string, VaultConfigEntry>> LoadVaultMappingsAsync() => Task.FromResult(_mappings);
    public Task<bool> UpdateVaultStatusAsync(string vaultName, string newStatus) => Task.FromResult(false);
    public Task<VaultConfigEntry?> GetVaultConfigAsync(string vaultName) =>
        Task.FromResult(_mappings.GetValueOrDefault(vaultName));
}

internal sealed class FakeMasterService : IKoreVaultMasterService
{
    public ComplianceValidationResult ComplianceResult { get; set; } = new()
    {
        IsCompliant = true,
        ComplianceScore = 1.0
    };

    public Exception? ValidationException { get; set; }
    public MasterComplianceRequest? LastRequest { get; private set; }
    public int ValidationCalls { get; private set; }
    public int SystemStatusCalls { get; private set; }

    public Task<VaultSystemStatus> GetSystemStatusAsync()
    {
        SystemStatusCalls++;
        throw new InvalidOperationException("System status must not be called by the compliance digest.");
    }

    public Task<ComplianceValidationResult> ValidateComplianceAsync(MasterComplianceRequest request)
    {
        ValidationCalls++;
        LastRequest = request;
        return ValidationException is null
            ? Task.FromResult(ComplianceResult)
            : Task.FromException<ComplianceValidationResult>(ValidationException);
    }

    public Task<VaultInitializationResult> InitializeMasterVaultAsync(MasterVaultRequest request) =>
        throw new InvalidOperationException("Write operation is not available in this test.");

    public Task<CrossVaultArbitrageResult> ExecuteArbitrageAsync(ArbitrageRequest request) =>
        throw new InvalidOperationException("Financial operation is not available in this test.");
}

internal sealed class FakeAuditTrail : IAuditTrail
{
    public List<string> Actions { get; } = new();

    public Task LogAsync(string action, object data)
    {
        Actions.Add(action);
        return Task.CompletedTask;
    }

    public Task LogAsync(AuditEntry entry) => Task.CompletedTask;
    public Task LogSecurityEventAsync(string eventType, string userId, object details) => Task.CompletedTask;
    public Task LogVaultOperationAsync(string vaultId, string operation, object details) => Task.CompletedTask;
    public Task LogComplianceEventAsync(string complianceType, object data) => Task.CompletedTask;
}

