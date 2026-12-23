namespace RTGSConnector.Module.Models;

/// <summary>
/// Deterministic pre-submission refusal: the rail endpoint is not provisioned.
/// Nothing was ever dispatched — this is failover-safe evidence of non-execution,
/// never an unknown outcome.
/// </summary>
public sealed class RailNotProvisionedException : InvalidOperationException
{
    public RailNotProvisionedException(string message) : base(message) { }
}
