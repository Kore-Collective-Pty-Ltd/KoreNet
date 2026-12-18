using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;

namespace KoreNet.Governance.Exceptions;

/// <summary>
/// Thrown when a transaction is rejected by the governance pipeline.
/// This exception is the fail-closed mechanism — no money moves without approval.
/// </summary>
public sealed class GovernanceRejectionException : Exception
{
    /// <summary>The governance verdict that caused the rejection.</summary>
    public GovernanceVerdict Verdict { get; }

    public GovernanceRejectionException(GovernanceVerdict verdict)
        : base($"Governance {verdict.Decision}: {verdict.ReasonCode} — {verdict.ReasonDescription} (EvalId: {verdict.EvaluationId}, TxnId: {verdict.TransactionId})")
    {
        Verdict = verdict;
    }

    public GovernanceRejectionException(GovernanceVerdict verdict, Exception innerException)
        : base($"Governance {verdict.Decision}: {verdict.ReasonCode} — {verdict.ReasonDescription} (EvalId: {verdict.EvaluationId}, TxnId: {verdict.TransactionId})", innerException)
    {
        Verdict = verdict;
    }
}
