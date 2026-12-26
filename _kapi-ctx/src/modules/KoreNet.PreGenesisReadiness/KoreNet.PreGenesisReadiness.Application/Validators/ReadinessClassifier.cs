using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Derives a domain classification and score from check results.
/// </summary>
public static class ReadinessClassifier
{
    /// <summary>
    /// Score counts only checks that were actually evaluated, so adding unimplemented checks
    /// cannot inflate it.
    /// </summary>
    public static (ReadinessClassification Classification, decimal Score) Classify(
        IReadOnlyList<CheckResult> checks)
    {
        if (checks.Count == 0)
        {
            return (ReadinessClassification.NotReady, 0);
        }

        var passed = checks.Count(c => c.Status == CheckStatus.Passed);
        var failed = checks.Count(c => c.Status is CheckStatus.Failed or CheckStatus.Error);
        var warnings = checks.Count(c => c.Status == CheckStatus.Warning);
        var skipped = checks.Count(c => c.Status == CheckStatus.Skipped);
        var evaluated = checks.Count - skipped;

        var score = evaluated > 0 ? Math.Round((decimal)passed / evaluated * 100, 2) : 0;

        var blockersUnresolved = checks.Count(c =>
            c.IsGenesisBlocker &&
            c.Status is CheckStatus.Failed or CheckStatus.Error or CheckStatus.Skipped);

        // A genesis blocker that was never evaluated is not a passing blocker.
        if (blockersUnresolved > 0)
        {
            return (ReadinessClassification.NotReady, score);
        }

        if (failed > 0)
        {
            return (ReadinessClassification.ReadyWithMajorExceptions, score);
        }

        if (warnings > 0 || skipped > 0)
        {
            return (ReadinessClassification.ReadyWithControlledExceptions, score);
        }

        return (ReadinessClassification.ReadyForGenesis, score);
    }
}
