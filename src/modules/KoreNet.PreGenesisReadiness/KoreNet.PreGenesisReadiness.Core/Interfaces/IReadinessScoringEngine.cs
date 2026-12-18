using KoreNet.PreGenesisReadiness.Core.Enums;

namespace KoreNet.PreGenesisReadiness.Core.Interfaces;

/// <summary>
/// Calculates readiness scores and classifications per domain and overall.
/// </summary>
public interface IReadinessScoringEngine
{
    /// <summary>
    /// Calculate domain-level classification from check results.
    /// </summary>
    (ReadinessClassification Classification, decimal Score) CalculateDomainScore(
        IReadOnlyList<CheckResult> checks);

    /// <summary>
    /// Calculate overall classification from all domain results.
    /// </summary>
    (ReadinessClassification Classification, decimal Score) CalculateOverallScore(
        IReadOnlyList<DomainValidationResult> domainResults);
}
