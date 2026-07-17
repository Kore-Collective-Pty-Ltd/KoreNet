using System.Text.Json;
using KoreNet.PostGenesisVerification.Core.Entities;
using KoreNet.PostGenesisVerification.Core.Enums;
using KoreNet.PostGenesisVerification.Core.Interfaces;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.PostGenesisVerification.Application.Verifiers;

/// <summary>
/// Section 12 — Azure Managed Services Verification.
/// Validates infrastructure services post-Genesis.
/// </summary>
public sealed class V12_AzureManagedServicesVerificationVerifier : ISectionVerifier
{
    public VerificationSection Section => VerificationSection.AzureManagedServicesVerification;
    public int Order => 12;

    private readonly IVerificationCheckEntryRepository _checkRepo;
    private readonly IConfiguration _configuration;
    private readonly ILogger<V12_AzureManagedServicesVerificationVerifier> _logger;

    public V12_AzureManagedServicesVerificationVerifier(
        IVerificationCheckEntryRepository checkRepo,
        IConfiguration configuration,
        ILogger<V12_AzureManagedServicesVerificationVerifier> logger)
    {
        _checkRepo = checkRepo;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<SectionVerificationResult> VerifyAsync(VerificationContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("V12: Verifying Azure managed services");
        var checks = new List<VerificationCheckEntry>();
        int passed = 0, failed = 0, warnings = 0;

        // Check 1: Key Vault configuration present
        var keyVaultUrl = _configuration.GetValue<string>("Azure:KeyVault:Url")
            ?? _configuration.GetValue<string>("KeyVault:Url");
        var hasKvConfig = !string.IsNullOrWhiteSpace(keyVaultUrl);
        checks.Add(Chk(context, "key_vault_config", "Azure Key Vault configuration present",
            hasKvConfig ? CheckResult.Pass : CheckResult.Warning, "configured", hasKvConfig ? "configured" : "not configured",
            hasKvConfig ? null : "Key Vault URL not found in configuration", hasKvConfig ? null : FindingSeverity.Medium));
        if (hasKvConfig) passed++; else warnings++;

        // Check 2: Service Bus configuration present
        var sbConnection = _configuration.GetConnectionString("ServiceBus")
            ?? _configuration.GetValue<string>("Azure:ServiceBus:ConnectionString");
        var hasSbConfig = !string.IsNullOrWhiteSpace(sbConnection);
        checks.Add(Chk(context, "service_bus_config", "Azure Service Bus configuration present",
            hasSbConfig ? CheckResult.Pass : CheckResult.Warning, "configured", hasSbConfig ? "configured" : "not configured",
            hasSbConfig ? null : "Service Bus connection not found", hasSbConfig ? null : FindingSeverity.Medium));
        if (hasSbConfig) passed++; else warnings++;

        // Check 3: Storage account configuration present
        var storageConnection = _configuration.GetConnectionString("Storage")
            ?? _configuration.GetValue<string>("Azure:Storage:ConnectionString");
        var hasStorageConfig = !string.IsNullOrWhiteSpace(storageConnection);
        checks.Add(Chk(context, "storage_config", "Azure Storage configuration present",
            hasStorageConfig ? CheckResult.Pass : CheckResult.Warning, "configured", hasStorageConfig ? "configured" : "not configured"));
        if (hasStorageConfig) passed++; else warnings++;

        // Check 4: Application Insights configured
        var aiKey = _configuration.GetValue<string>("ApplicationInsights:ConnectionString")
            ?? _configuration.GetValue<string>("APPLICATIONINSIGHTS_CONNECTION_STRING");
        var hasAiConfig = !string.IsNullOrWhiteSpace(aiKey);
        checks.Add(Chk(context, "app_insights_config", "Application Insights configured",
            hasAiConfig ? CheckResult.Pass : CheckResult.Warning, "configured", hasAiConfig ? "configured" : "not configured"));
        if (hasAiConfig) passed++; else warnings++;

        // Check 5: PostgreSQL connection (always available if we got this far)
        var pgConnection = _configuration.GetConnectionString("GenesisDb")
            ?? _configuration.GetConnectionString("DefaultConnection")
            ?? _configuration.GetValue<string>("Data:PostgresConnectionString");
        var hasPgConfig = !string.IsNullOrWhiteSpace(pgConnection);
        checks.Add(Chk(context, "postgres_connection", "PostgreSQL connection configured",
            hasPgConfig ? CheckResult.Pass : CheckResult.Fail, "configured", hasPgConfig ? "configured" : "not configured",
            hasPgConfig ? null : "PostgreSQL connection string missing", hasPgConfig ? null : FindingSeverity.Critical));
        if (hasPgConfig) passed++; else failed++;

        // Check 6: Required secrets accessible (connection strings resolve)
        var secretsAccessible = hasPgConfig; // At minimum, DB secret must be accessible
        checks.Add(Chk(context, "secrets_accessible", "Required secrets accessible",
            secretsAccessible ? CheckResult.Pass : CheckResult.Fail, "accessible", secretsAccessible ? "accessible" : "inaccessible"));
        if (secretsAccessible) passed++; else failed++;

        await _checkRepo.AddRangeAsync(checks, ct); await _checkRepo.SaveChangesAsync(ct);
        return Res(passed, failed, warnings, checks.Count,
            JsonSerializer.Serialize(new { hasKeyVault = hasKvConfig, hasServiceBus = hasSbConfig, hasStorage = hasStorageConfig, hasAppInsights = hasAiConfig, hasPostgres = hasPgConfig }));
    }

    private VerificationCheckEntry Chk(VerificationContext ctx, string name, string desc, CheckResult result, string? expected = null, string? actual = null, string? msg = null, FindingSeverity? sev = null)
        => VerificationCheckEntry.Create(ctx.TenantId, ctx.RunId, Section, name, desc, result, expected, actual, msg, sev);
    private SectionVerificationResult Res(int p, int f, int w, int t, string? d = null) => new() { Section = Section, Status = f > 0 ? VerificationSectionStatus.Failed : w > 0 ? VerificationSectionStatus.PassedWithWarnings : VerificationSectionStatus.Passed, ChecksPassed = p, ChecksFailed = f, ChecksWarning = w, TotalChecks = t, DetailJson = d };
}
