using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Services;

/// <summary>
/// Section 22 — Readiness Scoring and Classification.
/// Calculates readiness score per domain and overall.
/// </summary>
public sealed class ReadinessScoringEngine : IReadinessScoringEngine
{
    private readonly ILogger<ReadinessScoringEngine> _logger;

    /// <summary>
    /// Genesis blocker domains — failure in any of these blocks Genesis.
    /// </summary>
    private static readonly ReadinessDomain[] CriticalDomains =
    {
        ReadinessDomain.SignatoryAuthority,
        ReadinessDomain.PostgreSqlReadiness,
        ReadinessDomain.TreasuryTopology,
        ReadinessDomain.VaultTopology,
        ReadinessDomain.CorridorReadiness,
        ReadinessDomain.LedgerIntegrity,
        ReadinessDomain.KeyVaultSecretReadiness,
        ReadinessDomain.ApiReadiness,
        ReadinessDomain.BackgroundWorkerReadiness,
        ReadinessDomain.LedgerMergePrecondition
    };

    public ReadinessScoringEngine(ILogger<ReadinessScoringEngine> logger)
    {
        _logger = logger;
    }

    public (ReadinessClassification Classification, decimal Score) CalculateDomainScore(
        IReadOnlyList<CheckResult> checks)
    {
        if (checks.Count == 0)
            return (ReadinessClassification.NotReady, 0);

        var total = checks.Count;
        var passed = checks.Count(c => c.Status == CheckStatus.Passed);
        var warnings = checks.Count(c => c.Status == CheckStatus.Warning);
        var failed = checks.Count(c => c.Status == CheckStatus.Failed);
        var errors = checks.Count(c => c.Status == CheckStatus.Error);
        var blockersFailed = checks.Count(c =>
            (c.Status == CheckStatus.Failed || c.Status == CheckStatus.Error) && c.IsGenesisBlocker);

        var score = total > 0 ? Math.Round((decimal)passed / total * 100, 2) : 0;

        if (blockersFailed > 0)
        {
            _logger.LogWarning("Domain has {BlockerCount} genesis blocker failures. Classification: NotReady", blockersFailed);
            return (ReadinessClassification.NotReady, score);
        }

        if (failed > 0 || errors > 0)
        {
            _logger.LogWarning("Domain has {FailedCount} failures. Classification: ReadyWithMajorExceptions", failed + errors);
            return (ReadinessClassification.ReadyWithMajorExceptions, score);
        }

        if (warnings > 0)
        {
            _logger.LogInformation("Domain has {WarningCount} warnings. Classification: ReadyWithControlledExceptions", warnings);
            return (ReadinessClassification.ReadyWithControlledExceptions, score);
        }

        return (ReadinessClassification.ReadyForGenesis, score);
    }

    public (ReadinessClassification Classification, decimal Score) CalculateOverallScore(
        IReadOnlyList<DomainValidationResult> domainResults)
    {
        if (domainResults.Count == 0)
            return (ReadinessClassification.NotReady, 0);

        var totalChecks = domainResults.Sum(d => d.Checks.Count);
        var totalPassed = domainResults.Sum(d => d.Checks.Count(c => c.Status == CheckStatus.Passed));
        var overallScore = totalChecks > 0 ? Math.Round((decimal)totalPassed / totalChecks * 100, 2) : 0;

        // Check critical domain failures — any critical domain NOT_READY blocks Genesis
        var criticalFailures = domainResults
            .Where(d => CriticalDomains.Contains(d.Domain))
            .Where(d => d.Classification == ReadinessClassification.NotReady)
            .ToList();

        if (criticalFailures.Count > 0)
        {
            _logger.LogWarning("Critical domain failures detected in: {Domains}. Overall: NOT_READY",
                string.Join(", ", criticalFailures.Select(f => f.Domain)));
            return (ReadinessClassification.NotReady, overallScore);
        }

        // Check for any domain with major exceptions
        var majorExceptions = domainResults
            .Where(d => d.Classification == ReadinessClassification.ReadyWithMajorExceptions)
            .ToList();

        if (majorExceptions.Count > 0)
        {
            _logger.LogWarning("Major exceptions in domains: {Domains}. Overall: READY_WITH_MAJOR_EXCEPTIONS",
                string.Join(", ", majorExceptions.Select(f => f.Domain)));
            return (ReadinessClassification.ReadyWithMajorExceptions, overallScore);
        }

        // Check for controlled exceptions
        var controlledExceptions = domainResults
            .Where(d => d.Classification == ReadinessClassification.ReadyWithControlledExceptions)
            .ToList();

        if (controlledExceptions.Count > 0)
        {
            _logger.LogInformation("Controlled exceptions in domains: {Domains}. Overall: READY_WITH_CONTROLLED_EXCEPTIONS",
                string.Join(", ", controlledExceptions.Select(f => f.Domain)));
            return (ReadinessClassification.ReadyWithControlledExceptions, overallScore);
        }

        _logger.LogInformation("All domains passed. Overall: READY_FOR_GENESIS with score {Score}", overallScore);
        return (ReadinessClassification.ReadyForGenesis, overallScore);
    }
}
