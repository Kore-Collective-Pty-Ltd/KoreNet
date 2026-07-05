using KoreNet.Common.Enums;

namespace KoreNet.Common.Models;

/// <summary>
/// Rail summary for dashboard display
/// </summary>
public class RailSummary
{
    public string Name { get; set; } = string.Empty;
    public RailType Type { get; set; }
    public bool IsActive { get; set; }
    public int TransactionCount { get; set; }
    public decimal TotalVolume { get; set; }
    public string Currency { get; set; } = "USD";
    public DateTime? LastActivityAt { get; set; }
}

/// <summary>
/// Rail configuration for payment routing
/// </summary>
public class RailConfiguration
{
    public string Id { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public RailType Type { get; set; }
    public bool IsEnabled { get; set; } = true;
    public decimal MinAmount { get; set; }
    public decimal MaxAmount { get; set; }
    public List<string> SupportedCurrencies { get; set; } = new();
    public List<JurisdictionType> SupportedJurisdictions { get; set; } = new();
    public TimeSpan? CutoffTime { get; set; }
    public bool RequiresMultiSig { get; set; }
    public int? MultiSigThreshold { get; set; }
}
