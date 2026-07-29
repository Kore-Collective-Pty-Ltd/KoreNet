<<<<<<< HEAD
namespace KoreSwiftNet.Module.Services;

/// <summary>
/// Configuration for the shadow-mode SWIFT confirmation-escalation worker.
/// Bound from the "SwiftConfirmationEscalation" configuration section.
/// </summary>
public sealed class SwiftConfirmationEscalationOptions
{
    public const string SectionName = "SwiftConfirmationEscalation";

    /// <summary>
    /// Master switch. Default true = the worker identifies unconfirmed payments and
    /// issues status-request nudges through the fail-closed gateway, which returns
    /// NOT_SENT unless SWIFT_STATUS_REQUEST_OUTBOUND is armed. This setting never
    /// enables value-bearing pain.001/pacs.008 transmission and never moves money.
    /// </summary>
    public bool Enabled { get; set; } = true;

    /// <summary>How often to scan for unconfirmed payments.</summary>
    public TimeSpan PollInterval { get; set; } = TimeSpan.FromMinutes(5);

    /// <summary>Upper bound on escalations processed per cycle (back-pressure).</summary>
    public int MaxPerCycle { get; set; } = 200;

    /// <summary>"MT199" (free-format) or "pacs.028" (FIToFIPaymentStatusRequest).</summary>
    public string MessageType { get; set; } = "MT199";

    /// <summary>
    /// SLA escalation tiers, evaluated by payment age. The highest breached tier wins.
    /// Defaults: nudge at 2h, re-nudge at 6h, exception at 24h.
    /// </summary>
    public List<EscalationTier> Tiers { get; set; } = new()
    {
        new EscalationTier { Label = "NUDGE", AfterHours = 2 },
        new EscalationTier { Label = "RE_NUDGE", AfterHours = 6 },
        new EscalationTier { Label = "EXCEPTION", AfterHours = 24 },
    };
}

/// <summary>A single SLA escalation tier.</summary>
public sealed class EscalationTier
{
    public string Label { get; set; } = string.Empty;
    public double AfterHours { get; set; }
}
=======
namespace KoreSwiftNet.Module.Services;

/// <summary>
/// Configuration for the shadow-mode SWIFT confirmation-escalation worker.
/// Bound from the "SwiftConfirmationEscalation" configuration section.
/// </summary>
public sealed class SwiftConfirmationEscalationOptions
{
    public const string SectionName = "SwiftConfirmationEscalation";

    /// <summary>
    /// Master switch. Default true = the worker identifies unconfirmed payments and
    /// issues status-request nudges through the fail-closed gateway, which returns
    /// NOT_SENT unless SWIFT_STATUS_REQUEST_OUTBOUND is armed. This setting never
    /// enables value-bearing pain.001/pacs.008 transmission and never moves money.
    /// </summary>
    public bool Enabled { get; set; } = true;

    /// <summary>How often to scan for unconfirmed payments.</summary>
    public TimeSpan PollInterval { get; set; } = TimeSpan.FromMinutes(5);

    /// <summary>Upper bound on escalations processed per cycle (back-pressure).</summary>
    public int MaxPerCycle { get; set; } = 200;

    /// <summary>"MT199" (free-format) or "pacs.028" (FIToFIPaymentStatusRequest).</summary>
    public string MessageType { get; set; } = "MT199";

    /// <summary>
    /// SLA escalation tiers, evaluated by payment age. The highest breached tier wins.
    /// Defaults: nudge at 2h, re-nudge at 6h, exception at 24h.
    /// </summary>
    public List<EscalationTier> Tiers { get; set; } = new()
    {
        new EscalationTier { Label = "NUDGE", AfterHours = 2 },
        new EscalationTier { Label = "RE_NUDGE", AfterHours = 6 },
        new EscalationTier { Label = "EXCEPTION", AfterHours = 24 },
    };
}

/// <summary>A single SLA escalation tier.</summary>
public sealed class EscalationTier
{
    public string Label { get; set; } = string.Empty;
    public double AfterHours { get; set; }
}
>>>>>>> origin/main
