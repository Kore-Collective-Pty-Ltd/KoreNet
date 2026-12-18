using System.Text.Json.Serialization;
using KoreNet.Sentinel.Contracts.Enums;

namespace KoreNet.Sentinel.Contracts.DTOs;

/// <summary>
/// Transaction case data for Sentinel escalation workflow.
/// Contains all mandatory and optional fields per OpenAPI spec.
/// </summary>
public sealed class CaseDto
{
    [JsonPropertyName("kore_id")]
    public string KoreId { get; set; } = string.Empty;

    [JsonPropertyName("correlation_id")]
    public string CorrelationId { get; set; } = string.Empty;

    [JsonPropertyName("uetr")]
    public string? Uetr { get; set; }

    [JsonPropertyName("bank")]
    public string Bank { get; set; } = string.Empty;

    [JsonPropertyName("swift_bic")]
    public string? SwiftBic { get; set; }

    [JsonPropertyName("channel")]
    public string Channel { get; set; } = string.Empty;

    [JsonPropertyName("amount")]
    public decimal Amount { get; set; }

    [JsonPropertyName("currency")]
    public string Currency { get; set; } = string.Empty;

    [JsonPropertyName("value_date")]
    public DateOnly ValueDate { get; set; }

    [JsonPropertyName("posted_at_utc")]
    public DateTimeOffset PostedAtUtc { get; set; }

    [JsonPropertyName("ledger_hash_sha256")]
    public string LedgerHashSha256 { get; set; } = string.Empty;

    [JsonPropertyName("posting_reference")]
    public string? PostingReference { get; set; }

    [JsonPropertyName("ack_status")]
    public AckStatus AckStatus { get; set; }

    [JsonPropertyName("ack_types_seen")]
    public List<string> AckTypesSeen { get; set; } = new();

    [JsonPropertyName("current_tier")]
    public int CurrentTier { get; set; }

    [JsonPropertyName("current_state")]
    public SentinelState CurrentState { get; set; }

    [JsonPropertyName("risk_flags")]
    public List<string> RiskFlags { get; set; } = new();

    [JsonPropertyName("last_response_classification")]
    public ResponseClassification? LastResponseClassification { get; set; }
}
