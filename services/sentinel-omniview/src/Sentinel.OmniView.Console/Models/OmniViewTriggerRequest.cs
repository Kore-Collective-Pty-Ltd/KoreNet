using System.Text.Json.Serialization;

namespace Sentinel.OmniView.Console.Models;

public sealed class OmniViewTriggerRequest
{
    public OmniViewJobMode Mode { get; set; } = OmniViewJobMode.STANDARD;
    public DateTime? DateFrom { get; set; }
    public DateTime? DateTo { get; set; }
    public List<string>? AccountFilter { get; set; }
    public List<string>? Accounts { get; set; }
    public bool DryRun { get; set; } = false;
    public bool EnforceVisibility { get; set; } = false;
    public string Profile { get; set; } = "default";
    public string LickLevel { get; set; } = "standard";
    public bool AnchorToBlockchain { get; set; } = false;
    public bool BroadcastToUll { get; set; } = true;
    public bool GenerateReports { get; set; } = true;
    public List<string>? ReportFormats { get; set; }
    public GodModeAuthorizationRequest? GodModeAuthorization { get; set; }

    public bool IncludeInternalLedgers { get; set; } = true;
    public bool IncludeKorevault { get; set; } = true;
    public bool IncludeKorechain { get; set; } = true;
    public bool IncludeGateways { get; set; } = true;
    public bool IncludeSwiftIso { get; set; } = true;
    public bool IncludeBankCoreApis { get; set; } = true;
    public bool IncludeOpenBanking { get; set; } = true;
    public bool IncludeCardProcessors { get; set; } = true;

    public List<string>? BankFilter { get; set; }
    public List<string>? RegionFilter { get; set; }
    public List<string>? CurrencyFilter { get; set; }
    public List<string>? RegulatorFilter { get; set; }
    public List<string>? DealFilter { get; set; }
    public List<string>? CounterpartyFilter { get; set; }

    public bool AnchorAllTransactions { get; set; } = false;
    public bool EmitUvEvents { get; set; } = false;
    public bool EmitPerTxnKrpt { get; set; } = false;
    public string? ReportingMode { get; set; }
}

public sealed class GodModeAuthorizationRequest
{
    [JsonPropertyName("authorized_by")]
    public string AuthorizedBy { get; set; } = string.Empty;

    [JsonPropertyName("authorization_reason")]
    public string AuthorizationReason { get; set; } = string.Empty;

    [JsonPropertyName("lick_signature")]
    public string LickSignature { get; set; } = string.Empty;

    [JsonPropertyName("confirmation_code")]
    public string ConfirmationCode { get; set; } = string.Empty;
}

public sealed class OmniViewTriggerResponse
{
    public bool Success { get; set; }
    public string JobRunId { get; set; } = string.Empty;
    public string KrptId { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
    public DateTime TriggeredAt { get; set; } = DateTime.UtcNow;
}
