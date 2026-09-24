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
        var skipped = checks.Count(c => c.Status == CheckStatus.Skipped);
        var evaluated = total - skipped;

        // A genesis blocker that was never evaluated is not a passing blocker.
        var blockersUnresolved = checks.Count(c =>
            c.IsGenesisBlocker &&
            c.Status is CheckStatus.Failed or CheckStatus.Error or CheckStatus.Skipped);

        // Unevaluated checks are excluded from the denominator so they cannot inflate the score.
        var score = evaluated > 0 ? Math.Round((decimal)passed / evaluated * 100, 2) : 0;

        if (blockersUnresolved > 0)
        {
            _logger.LogWarning(
                "Domain has {BlockerCount} unresolved genesis blockers ({Skipped} unevaluated). Classification: NotReady",
                blockersUnresolved, skipped);
            return (ReadinessClassification.NotReady, score);
        }

        if (failed > 0 || errors > 0)
        {
            _logger.LogWarning("Domain has {FailedCount} failures. Classification: ReadyWithMajorExceptions", failed + errors);
            return (ReadinessClassification.ReadyWithMajorExceptions, score);
        }

        if (warnings > 0 || skipped > 0)
        {
            _logger.LogInformation(
                "Domain has {WarningCount} warnings and {Skipped} unevaluated checks. Classification: ReadyWithControlledExceptions",
                warnings, skipped);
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
        var totalSkipped = domainResults.Sum(d => d.Checks.Count(c => c.Status == CheckStatus.Skipped));
        var totalPassed = domainResults.Sum(d => d.Checks.Count(c => c.Status == CheckStatus.Passed));
        var totalEvaluated = totalChecks - totalSkipped;
        var overallScore = totalEvaluated > 0 ? Math.Round((decimal)totalPassed / totalEvaluated * 100, 2) : 0;

        // A genesis blocker is blocking wherever it occurs. Gating this on a hardcoded list of
        // critical domains let blockers in every other domain through: GoLiveControl was absent
        // from that list while being the only domain able to produce a failure, so runs reported
        // ReadyForGenesis with a non-zero blocker count.
        var unresolvedBlockers = domainResults
            .SelectMany(d => d.Checks)
            .Count(c => c.IsGenesisBlocker &&
                        c.Status is CheckStatus.Failed or CheckStatus.Error or CheckStatus.Skipped);

        if (unresolvedBlockers > 0)
        {
            var domains = domainResults
                .Where(d => d.Checks.Any(c => c.IsGenesisBlocker &&
                            c.Status is CheckStatus.Failed or CheckStatus.Error or CheckStatus.Skipped))
                .Select(d => d.Domain.ToString());

            _logger.LogWarning(
                "{BlockerCount} unresolved genesis blockers in: {Domains}. Overall: NOT_READY",
                unresolvedBlockers, string.Join(", ", domains));
            return (ReadinessClassification.NotReady, overallScore);
        }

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
