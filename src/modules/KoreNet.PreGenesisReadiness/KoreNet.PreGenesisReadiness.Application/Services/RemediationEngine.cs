using KoreNet.PreGenesisReadiness.Core.Entities;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Services;

/// <summary>
/// Section 23 — Remediation Engine.
/// Creates remediation records from failed or warning checks.
/// </summary>
public sealed class RemediationEngine : IRemediationEngine
{
    private readonly IRemediationRecordRepository _remediationRepo;
    private readonly ILogger<RemediationEngine> _logger;

    public RemediationEngine(
        IRemediationRecordRepository remediationRepo,
        ILogger<RemediationEngine> logger)
    {
        _remediationRepo = remediationRepo;
        _logger = logger;
    }

    public async Task<IReadOnlyList<RemediationRecord>> CreateRemediationsFromChecksAsync(
        Guid tenantId,
        Guid runId,
        IReadOnlyList<CheckResult> failedChecks,
        ReadinessDomain domain,
        CancellationToken ct = default)
    {
        var remediations = new List<RemediationRecord>();

        foreach (var check in failedChecks.Where(c =>
            c.Status == CheckStatus.Failed || c.Status == CheckStatus.Warning || c.Status == CheckStatus.Error))
        {
            var severity = MapSeverity(check);
            var isBlocker = check.IsGenesisBlocker && check.Status != CheckStatus.Warning;

            var record = RemediationRecord.Create(
                tenantId: tenantId,
                runId: runId,
                domain: domain,
                entityReference: check.EntityReference,
                issueType: MapIssueType(check),
                severity: severity,
                blockerFlag: isBlocker,
                recommendedAction: GenerateRecommendedAction(check, domain),
                ownerModule: MapOwnerModule(domain),
                dependentComponentsJson: GenerateDependentComponents(check, domain),
                dependencyChainJson: GenerateDependencyChain(check, domain));

            remediations.Add(record);

            _logger.LogWarning(
                "Remediation created: Domain={Domain}, Entity={Entity}, Issue={Issue}, Severity={Severity}, Blocker={Blocker}",
                domain, check.EntityReference, check.CheckName, severity, isBlocker);
        }

        if (remediations.Count > 0)
        {
            await _remediationRepo.AddRangeAsync(remediations, ct);
            await _remediationRepo.SaveChangesAsync(ct);
        }

        return remediations;
    }

    public async Task<IReadOnlyList<RemediationRecord>> GetUnresolvedRemediationsAsync(CancellationToken ct = default)
    {
        return await _remediationRepo.GetUnresolvedAsync(ct);
    }

    public async Task ResolveRemediationAsync(Guid remediationId, string resolvedBy, string? notes = null, CancellationToken ct = default)
    {
        var record = await _remediationRepo.GetByIdAsync(remediationId, ct);
        if (record is null)
            throw new InvalidOperationException($"Remediation record {remediationId} not found");

        record.MarkResolved(resolvedBy, notes);
        await _remediationRepo.UpdateAsync(record, ct);
        await _remediationRepo.SaveChangesAsync(ct);

        _logger.LogInformation("Remediation {Id} resolved by {Actor}", remediationId, resolvedBy);
    }

    private static RemediationSeverity MapSeverity(CheckResult check)
    {
        return check.Status switch
        {
            CheckStatus.Error when check.IsGenesisBlocker => RemediationSeverity.Critical,
            CheckStatus.Failed when check.IsGenesisBlocker => RemediationSeverity.Critical,
            CheckStatus.Failed => RemediationSeverity.High,
            CheckStatus.Warning when check.IsGenesisBlocker => RemediationSeverity.High,
            CheckStatus.Warning => RemediationSeverity.Medium,
            _ => RemediationSeverity.Info
        };
    }

    private static string MapIssueType(CheckResult check)
    {
        return check.Status switch
        {
            CheckStatus.Error => "system_error",
            CheckStatus.Failed when check.IsGenesisBlocker => "genesis_blocker",
            CheckStatus.Failed => "configuration_missing",
            CheckStatus.Warning => "configuration_warning",
            _ => "informational"
        };
    }

    private static string GenerateRecommendedAction(CheckResult check, ReadinessDomain domain)
    {
        return $"Investigate and resolve '{check.CheckName}' for entity '{check.EntityReference}' " +
               $"in domain '{domain}'. Detail: {check.StatusDetail}";
    }

    private static string MapOwnerModule(ReadinessDomain domain)
    {
        return domain switch
        {
            ReadinessDomain.InstitutionOnboarding => "KoreGovernance",
            ReadinessDomain.SignatoryAuthority => "KoreGovernance",
            ReadinessDomain.AccountIssuance => "KoreAccounts",
            ReadinessDomain.AccountNumberRegistration => "KoreAccounts",
            ReadinessDomain.TreasuryTopology => "KoreTreasury",
            ReadinessDomain.VaultTopology => "KoreVault",
            ReadinessDomain.VaultHydration => "KoreVault",
            ReadinessDomain.CorridorReadiness => "KoreRouter",
            ReadinessDomain.CorrespondentLinkage => "KoreRouter",
            ReadinessDomain.ToggleDependency => "KoreConfig",
            ReadinessDomain.LedgerIntegrity => "KoreLedger",
            ReadinessDomain.LedgerMergePrecondition => "KoreLedger",
            ReadinessDomain.ReconciliationReadiness => "KoreReconcile",
            ReadinessDomain.PaymentRemediation => "KorePay",
            ReadinessDomain.ApiReadiness => "KoreNet.API",
            ReadinessDomain.BackgroundWorkerReadiness => "KoreOrchestrator",
            ReadinessDomain.PostgreSqlReadiness => "KoreNet.Infrastructure",
            ReadinessDomain.AzureInfrastructure => "KoreNet.Infrastructure",
            ReadinessDomain.KeyVaultSecretReadiness => "KoreNet.Infrastructure",
            ReadinessDomain.TelemetryObservability => "KorePulse",
            ReadinessDomain.SecurityAccessControl => "KoreGuard",
            ReadinessDomain.GoLiveControl => "KoreGovernance",
            _ => "Unknown"
        };
    }

    private static string? GenerateDependentComponents(CheckResult check, ReadinessDomain domain)
    {
        // Return JSON array of dependent components based on domain
        return System.Text.Json.JsonSerializer.Serialize(new[] { MapOwnerModule(domain) });
    }

    private static string? GenerateDependencyChain(CheckResult check, ReadinessDomain domain)
    {
        return System.Text.Json.JsonSerializer.Serialize(new { domain = domain.ToString(), check = check.CheckName });
    }
}
