namespace Sentinel.Module.Entities;

/// <summary>
/// Common pattern types for tracking.
/// </summary>
public static class PatternTypes
{
    public const string SLA_BREACH = "SLA_BREACH";
    public const string EVIDENCE_DELAY = "EVIDENCE_DELAY";
    public const string STATE_DIVERGENCE = "STATE_DIVERGENCE";
    public const string REJECTION = "REJECTION";
    public const string RETURN = "RETURN";
    public const string ESCALATION = "ESCALATION";
    public const string TIMEOUT = "TIMEOUT";
    public const string MANUAL_INTERVENTION = "MANUAL_INTERVENTION";
}
