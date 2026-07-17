namespace KoreNet.Sentinel.Worker.Services;

/// <summary>
/// Configuration options for visibility SLA timings.
/// Configurable per rail + bank with fallback to defaults.
/// </summary>
public class VisibilitySlaOptions
{
    /// <summary>
    /// Default escalation ladder in minutes: [10, 30, 60, 120].
    /// </summary>
    public int[] DefaultEscalationLadderMinutes { get; set; } = { 10, 30, 60, 120 };

    /// <summary>
    /// Maximum escalation level (0-indexed, so 4 means levels 1-4).
    /// </summary>
    public int MaxEscalationLevel { get; set; } = 4;

    /// <summary>
    /// Rail-specific SLA configurations.
    /// </summary>
    public Dictionary<string, RailSlaConfig> RailConfigs { get; set; } = new();

    /// <summary>
    /// Bank-specific SLA configurations (overrides rail defaults).
    /// Key format: "RAIL:BANK" (e.g., "EFT:FIRNZAJJ").
    /// </summary>
    public Dictionary<string, RailSlaConfig> BankConfigs { get; set; } = new();

    /// <summary>
    /// Gets the escalation ladder for a specific rail and bank.
    /// Checks bank-specific config first, then rail config, then defaults.
    /// </summary>
    public int[] GetEscalationLadder(string rail, string bank)
    {
        var bankKey = $"{rail}:{bank}";
        
        if (BankConfigs.TryGetValue(bankKey, out var bankConfig) && bankConfig.EscalationLadderMinutes?.Length > 0)
        {
            return bankConfig.EscalationLadderMinutes;
        }

        if (RailConfigs.TryGetValue(rail, out var railConfig) && railConfig.EscalationLadderMinutes?.Length > 0)
        {
            return railConfig.EscalationLadderMinutes;
        }

        return DefaultEscalationLadderMinutes;
    }

    /// <summary>
    /// Gets the escalation channels for a specific level.
    /// </summary>
    public string[] GetChannelsForLevel(int level, string rail, string bank)
    {
        var bankKey = $"{rail}:{bank}";

        if (BankConfigs.TryGetValue(bankKey, out var bankConfig) && bankConfig.LevelChannels?.TryGetValue(level, out var bankChannels) == true)
        {
            return bankChannels;
        }

        if (RailConfigs.TryGetValue(rail, out var railConfig) && railConfig.LevelChannels?.TryGetValue(level, out var railChannels) == true)
        {
            return railChannels;
        }

        return level switch
        {
            1 => new[] { "Teams", "Bank", "KORS" },
            2 => new[] { "Teams", "Email", "Bank", "KORS", "GBCC" },
            3 => new[] { "Teams", "Email", "CRM", "Bank", "KORS", "GBCC" },
            4 => new[] { "Teams", "Email", "CRM", "ServiceBus", "Bank", "KORS", "GBCC" },
            _ => new[] { "Teams" }
        };
    }
}

/// <summary>
/// SLA configuration for a specific rail or bank.
/// </summary>
public class RailSlaConfig
{
    /// <summary>
    /// Escalation ladder in minutes for this rail/bank.
    /// </summary>
    public int[]? EscalationLadderMinutes { get; set; }

    /// <summary>
    /// Channels to use for each escalation level.
    /// Key is level (1-4), value is array of channel names.
    /// </summary>
    public Dictionary<int, string[]>? LevelChannels { get; set; }

    /// <summary>
    /// Additional recipients for this rail/bank.
    /// </summary>
    public EscalationRecipients? Recipients { get; set; }
}

/// <summary>
/// Escalation recipients configuration.
/// </summary>
public class EscalationRecipients
{
    /// <summary>
    /// Teams channel webhook URLs.
    /// </summary>
    public string[]? TeamsWebhooks { get; set; }

    /// <summary>
    /// Email addresses for escalation.
    /// </summary>
    public string[]? EmailAddresses { get; set; }

    /// <summary>
    /// CRM queue or assignment group.
    /// </summary>
    public string? CrmQueue { get; set; }
}
