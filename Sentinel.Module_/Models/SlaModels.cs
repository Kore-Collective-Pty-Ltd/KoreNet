using Sentinel.Module.Enums;

namespace Sentinel.Module.Models;

/// <summary>
/// SLA profile for a rail type.
/// </summary>
public class SlaProfile
{
    /// <summary>Rail type this profile applies to</summary>
    public RailType RailType { get; set; }

    /// <summary>Profile name</summary>
    public string ProfileName { get; set; } = "DEFAULT";

    /// <summary>Expected evidence items with SLA deadlines</summary>
    public List<SlaExpectation> Expectations { get; set; } = new();
}

/// <summary>
/// Individual SLA expectation within a profile.
/// </summary>
public class SlaExpectation
{
    /// <summary>Type of evidence expected</summary>
    public EvidenceType EvidenceType { get; set; }

    /// <summary>SLA duration in minutes from transaction creation</summary>
    public int SlaMinutes { get; set; }

    /// <summary>Description of the expectation</summary>
    public string Description { get; set; } = string.Empty;

    /// <summary>Whether this evidence is required for state progression</summary>
    public bool IsRequired { get; set; } = true;
}

/// <summary>
/// Result of SLA breach check.
/// </summary>
public class SlaBreachResult
{
    /// <summary>Transaction ID</summary>
    public Guid TransactionId { get; set; }

    /// <summary>KoreId of the transaction</summary>
    public string KoreId { get; set; } = string.Empty;

    /// <summary>Expected evidence ID</summary>
    public Guid ExpectedEvidenceId { get; set; }

    /// <summary>Type of evidence that was missed</summary>
    public EvidenceType MissedEvidenceType { get; set; }

    /// <summary>When the evidence was due</summary>
    public DateTime DueByUtc { get; set; }

    /// <summary>How long overdue (in seconds)</summary>
    public long OverdueSeconds { get; set; }

    /// <summary>ID of the timeout breach evidence created</summary>
    public Guid TimeoutBreachEvidenceId { get; set; }

    /// <summary>ID of the sentinel event created</summary>
    public Guid SentinelEventId { get; set; }

    /// <summary>Whether escalation was triggered</summary>
    public bool EscalationTriggered { get; set; }

    /// <summary>New escalation tier if escalation occurred</summary>
    public int? NewEscalationTier { get; set; }
}

/// <summary>
/// Static SLA profiles for different rail types.
/// </summary>
public static class SlaProfiles
{
    /// <summary>
    /// Get the default SLA profile for a rail type.
    /// </summary>
    public static SlaProfile GetProfile(RailType railType)
    {
        return railType switch
        {
            RailType.FEDWIRE => FedwireProfile,
            RailType.SEPA => SepaProfile,
            RailType.SWIFT => SwiftProfile,
            RailType.WISE => WiseProfile,
            RailType.UMA => UmaProfile,
            RailType.STRIPE => StripeProfile,
            RailType.PAYSTACK => PaystackProfile,
            RailType.RTGS => RtgsProfile,
            RailType.ACH => AchProfile,
            RailType.BACS => BacsProfile,
            RailType.CHAPS => ChapsProfile,
            RailType.INTERNAL => InternalProfile,
            _ => DefaultProfile
        };
    }

    /// <summary>Fedwire SLA profile</summary>
    public static SlaProfile FedwireProfile => new()
    {
        RailType = RailType.FEDWIRE,
        ProfileName = "FEDWIRE",
        Expectations = new List<SlaExpectation>
        {
            new() { EvidenceType = EvidenceType.BANK_ACK, SlaMinutes = 30, Description = "Bank ACK due T+0 30m" },
            new() { EvidenceType = EvidenceType.MT910, SlaMinutes = 240, Description = "MT910 due T+0 4h" },
            new() { EvidenceType = EvidenceType.MT950, SlaMinutes = 1440, Description = "MT950 due T+1 EOD" }
        }
    };

    /// <summary>SEPA SLA profile</summary>
    public static SlaProfile SepaProfile => new()
    {
        RailType = RailType.SEPA,
        ProfileName = "SEPA",
        Expectations = new List<SlaExpectation>
        {
            new() { EvidenceType = EvidenceType.CAMT054, SlaMinutes = 1440, Description = "CAMT054 due T+1" },
            new() { EvidenceType = EvidenceType.CAMT053, SlaMinutes = 1440, Description = "CAMT053 due T+1 EOD" }
        }
    };

    /// <summary>SWIFT SLA profile</summary>
    public static SlaProfile SwiftProfile => new()
    {
        RailType = RailType.SWIFT,
        ProfileName = "SWIFT",
        Expectations = new List<SlaExpectation>
        {
            new() { EvidenceType = EvidenceType.SWIFT_GPI_ACK, SlaMinutes = 60, Description = "SWIFT GPI ACK due T+0 1h" },
            new() { EvidenceType = EvidenceType.MT910, SlaMinutes = 1440, Description = "MT910 due T+0-T+1" },
            new() { EvidenceType = EvidenceType.MT950, SlaMinutes = 1440, Description = "MT950 due T+1" }
        }
    };

    /// <summary>Wise SLA profile</summary>
    public static SlaProfile WiseProfile => new()
    {
        RailType = RailType.WISE,
        ProfileName = "WISE",
        Expectations = new List<SlaExpectation>
        {
            new() { EvidenceType = EvidenceType.PROVIDER_ACK, SlaMinutes = 5, Description = "Provider ACK due 5m" },
            new() { EvidenceType = EvidenceType.PROVIDER_CREDIT_ACK, SlaMinutes = 120, Description = "Provider credit ACK due 2h" },
            new() { EvidenceType = EvidenceType.PROVIDER_SETTLED_ACK, SlaMinutes = 1440, Description = "Provider settled ACK due 24h" }
        }
    };

    /// <summary>UMA SLA profile</summary>
    public static SlaProfile UmaProfile => new()
    {
        RailType = RailType.UMA,
        ProfileName = "UMA",
        Expectations = new List<SlaExpectation>
        {
            new() { EvidenceType = EvidenceType.PROVIDER_ACK, SlaMinutes = 5, Description = "Provider ACK due 5m" },
            new() { EvidenceType = EvidenceType.PROVIDER_CREDIT_ACK, SlaMinutes = 120, Description = "Provider credit ACK due 2h" },
            new() { EvidenceType = EvidenceType.PROVIDER_SETTLED_ACK, SlaMinutes = 1440, Description = "Provider settled ACK due 24h" }
        }
    };

    /// <summary>Stripe SLA profile</summary>
    public static SlaProfile StripeProfile => new()
    {
        RailType = RailType.STRIPE,
        ProfileName = "STRIPE",
        Expectations = new List<SlaExpectation>
        {
            new() { EvidenceType = EvidenceType.PROVIDER_ACK, SlaMinutes = 5, Description = "Provider ACK due 5m" },
            new() { EvidenceType = EvidenceType.PROVIDER_CREDIT_ACK, SlaMinutes = 120, Description = "Provider credit ACK due 2h" },
            new() { EvidenceType = EvidenceType.PROVIDER_SETTLED_ACK, SlaMinutes = 1440, Description = "Provider settled ACK due 24h" }
        }
    };

    /// <summary>Paystack SLA profile</summary>
    public static SlaProfile PaystackProfile => new()
    {
        RailType = RailType.PAYSTACK,
        ProfileName = "PAYSTACK",
        Expectations = new List<SlaExpectation>
        {
            new() { EvidenceType = EvidenceType.PROVIDER_ACK, SlaMinutes = 5, Description = "Provider ACK due 5m" },
            new() { EvidenceType = EvidenceType.PROVIDER_CREDIT_ACK, SlaMinutes = 120, Description = "Provider credit ACK due 2h" },
            new() { EvidenceType = EvidenceType.PROVIDER_SETTLED_ACK, SlaMinutes = 1440, Description = "Provider settled ACK due 24h" }
        }
    };

    /// <summary>RTGS SLA profile</summary>
    public static SlaProfile RtgsProfile => new()
    {
        RailType = RailType.RTGS,
        ProfileName = "RTGS",
        Expectations = new List<SlaExpectation>
        {
            new() { EvidenceType = EvidenceType.BANK_ACK, SlaMinutes = 30, Description = "Bank ACK due T+0 30m" },
            new() { EvidenceType = EvidenceType.MT910, SlaMinutes = 240, Description = "MT910 due T+0 4h" },
            new() { EvidenceType = EvidenceType.MT950, SlaMinutes = 1440, Description = "MT950 due T+1 EOD" }
        }
    };

    /// <summary>ACH SLA profile</summary>
    public static SlaProfile AchProfile => new()
    {
        RailType = RailType.ACH,
        ProfileName = "ACH",
        Expectations = new List<SlaExpectation>
        {
            new() { EvidenceType = EvidenceType.BANK_ACK, SlaMinutes = 60, Description = "Bank ACK due T+0 1h" },
            new() { EvidenceType = EvidenceType.STATEMENT_LINE, SlaMinutes = 2880, Description = "Statement line due T+2" }
        }
    };

    /// <summary>BACS SLA profile</summary>
    public static SlaProfile BacsProfile => new()
    {
        RailType = RailType.BACS,
        ProfileName = "BACS",
        Expectations = new List<SlaExpectation>
        {
            new() { EvidenceType = EvidenceType.BANK_ACK, SlaMinutes = 60, Description = "Bank ACK due T+0 1h" },
            new() { EvidenceType = EvidenceType.STATEMENT_LINE, SlaMinutes = 4320, Description = "Statement line due T+3" }
        }
    };

    /// <summary>CHAPS SLA profile</summary>
    public static SlaProfile ChapsProfile => new()
    {
        RailType = RailType.CHAPS,
        ProfileName = "CHAPS",
        Expectations = new List<SlaExpectation>
        {
            new() { EvidenceType = EvidenceType.BANK_ACK, SlaMinutes = 30, Description = "Bank ACK due T+0 30m" },
            new() { EvidenceType = EvidenceType.MT910, SlaMinutes = 240, Description = "MT910 due T+0 4h" }
        }
    };

    /// <summary>Internal transfer SLA profile</summary>
    public static SlaProfile InternalProfile => new()
    {
        RailType = RailType.INTERNAL,
        ProfileName = "INTERNAL",
        Expectations = new List<SlaExpectation>
        {
            new() { EvidenceType = EvidenceType.BANK_ACK, SlaMinutes = 5, Description = "Internal ACK due 5m" }
        }
    };

    /// <summary>Default SLA profile</summary>
    public static SlaProfile DefaultProfile => new()
    {
        RailType = RailType.SWIFT,
        ProfileName = "DEFAULT",
        Expectations = new List<SlaExpectation>
        {
            new() { EvidenceType = EvidenceType.BANK_ACK, SlaMinutes = 60, Description = "Bank ACK due 1h" },
            new() { EvidenceType = EvidenceType.MT910, SlaMinutes = 1440, Description = "MT910 due T+1" },
            new() { EvidenceType = EvidenceType.MT950, SlaMinutes = 2880, Description = "MT950 due T+2" }
        }
    };
}
