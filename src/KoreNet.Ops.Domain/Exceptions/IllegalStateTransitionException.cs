namespace KoreNet.Ops.Domain.Exceptions;

using KoreNet.Ops.Domain.Enums;

public sealed class IllegalStateTransitionException : DomainException
{
    public UvVisibilityState FromState { get; }
    public UvVisibilityState ToState { get; }

    public IllegalStateTransitionException(UvVisibilityState from, UvVisibilityState to)
        : base($"Illegal UV visibility transition from {from} to {to}.")
    {
        FromState = from;
        ToState = to;
    }
}
