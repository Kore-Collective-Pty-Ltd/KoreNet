using System.Text.Json.Serialization;

namespace KoreNet.Shared.Contracts.Models;

/// <summary>
/// Bank account profile model that mirrors the /config/accounts schema.
/// Adding accounts for a new bank requires only creating a new YAML config file - no code changes.
/// </summary>
public class BankAccountProfile
{
    [JsonPropertyName("bankCode")]
    public string BankCode { get; set; } = string.Empty;

    [JsonPropertyName("bankName")]
    public string BankName { get; set; } = string.Empty;

    [JsonPropertyName("swiftCode")]
    public string SwiftCode { get; set; } = string.Empty;

    [JsonPropertyName("baseCurrency")]
    public string BaseCurrency { get; set; } = string.Empty;

    [JsonPropertyName("ledgerModelType")]
    public string LedgerModelType { get; set; } = "NOSTRO_VOSTRO";

    [JsonPropertyName("accounts")]
    public List<LedgerAccountConfig> Accounts { get; set; } = new();

    [JsonPropertyName("ledgerSyncTargets")]
    public List<string> LedgerSyncTargets { get; set; } = new();

    [JsonPropertyName("complianceStatus")]
    public AccountComplianceStatusConfig ComplianceStatus { get; set; } = new();
}

public class LedgerAccountConfig
{
    [JsonPropertyName("accountId")]
    public string AccountId { get; set; } = string.Empty;

    [JsonPropertyName("accountName")]
    public string AccountName { get; set; } = string.Empty;

    [JsonPropertyName("accountType")]
    public string AccountType { get; set; } = string.Empty;

    [JsonPropertyName("accountClass")]
    public string AccountClass { get; set; } = string.Empty;

    [JsonPropertyName("currency")]
    public string Currency { get; set; } = string.Empty;

    [JsonPropertyName("glCode")]
    public string GlCode { get; set; } = string.Empty;

    [JsonPropertyName("status")]
    public string Status { get; set; } = "ACTIVE";

    [JsonPropertyName("koreId")]
    public string KoreId { get; set; } = string.Empty;

    [JsonPropertyName("visibilityState")]
    public string VisibilityState { get; set; } = "AVAILABLE";

    [JsonPropertyName("syncTargets")]
    public List<string> SyncTargets { get; set; } = new();

    [JsonPropertyName("overdraftAllowed")]
    public bool OverdraftAllowed { get; set; }

    [JsonPropertyName("overdraftLimit")]
    public decimal OverdraftLimit { get; set; }

    [JsonPropertyName("minimumBalance")]
    public decimal MinimumBalance { get; set; }

    [JsonPropertyName("dailyLimit")]
    public decimal DailyLimit { get; set; }

    [JsonPropertyName("kycStatus")]
    public string KycStatus { get; set; } = "VERIFIED";

    [JsonPropertyName("amlStatus")]
    public string AmlStatus { get; set; } = "CLEARED";
}

public class AccountComplianceStatusConfig
{
    [JsonPropertyName("kycStatus")]
    public string KycStatus { get; set; } = "VERIFIED";

    [JsonPropertyName("amlStatus")]
    public string AmlStatus { get; set; } = "CLEARED";

    [JsonPropertyName("sanctionsScreening")]
    public string SanctionsScreening { get; set; } = "CLEARED";

    [JsonPropertyName("lastReviewDate")]
    public string LastReviewDate { get; set; } = string.Empty;
}
