namespace KoreNet.Ops.Domain.Exceptions;

using KoreNet.Ops.Domain.Enums;

public sealed class InsufficientEvidenceException : DomainException
{
    public UvVisibilityState FromState { get; }
    public UvVisibilityState ToState { get; }
    public ReasonCode Reason { get; }

    public InsufficientEvidenceException(UvVisibilityState from, UvVisibilityState to, ReasonCode reason)
        : base($"Insufficient evidence for transition {from} → {to}: {reason}")
    {
        FromState = from;
        ToState = to;
        Reason = reason;
    }
}
