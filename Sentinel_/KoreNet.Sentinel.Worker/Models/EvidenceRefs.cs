using System.Text.Json.Serialization;

namespace KoreNet.Sentinel.Worker.Models;

/// <summary>
/// Evidence references for payment visibility tracking.
/// Stored as JSONB in the database.
/// </summary>
public class EvidenceRefs
{
    /// <summary>
    /// EFT confirmation ID from the bank.
    /// </summary>
    [JsonPropertyName("eftConfirmationId")]
    public string? EftConfirmationId { get; set; }

    /// <summary>
    /// SWIFT UETR (Unique End-to-End Transaction Reference).
    /// </summary>
    [JsonPropertyName("uetr")]
    public string? Uetr { get; set; }

    /// <summary>
    /// Proof of Payment ID.
    /// </summary>
    [JsonPropertyName("popId")]
    public string? PopId { get; set; }

    /// <summary>
    /// Credit confirmation ID from the receiving bank.
    /// </summary>
    [JsonPropertyName("creditConfirmationId")]
    public string? CreditConfirmationId { get; set; }

    /// <summary>
    /// Transaction Reference Number.
    /// </summary>
    [JsonPropertyName("trn")]
    public string? Trn { get; set; }

    /// <summary>
    /// KoreNet internal transaction ID.
    /// </summary>
    [JsonPropertyName("koreTransactionId")]
    public string? KoreTransactionId { get; set; }

    /// <summary>
    /// Sending bank ACK reference.
    /// </summary>
    [JsonPropertyName("sendingBankAck")]
    public string? SendingBankAck { get; set; }

    /// <summary>
    /// Clearing bank ACK reference.
    /// </summary>
    [JsonPropertyName("clearingBankAck")]
    public string? ClearingBankAck { get; set; }

    /// <summary>
    /// Receiving bank ACK reference.
    /// </summary>
    [JsonPropertyName("receivingBankAck")]
    public string? ReceivingBankAck { get; set; }

    /// <summary>
    /// Evidence pack reference ID.
    /// </summary>
    [JsonPropertyName("evidencePackId")]
    public string? EvidencePackId { get; set; }

    /// <summary>
    /// MT103 message reference.
    /// </summary>
    [JsonPropertyName("mt103Ref")]
    public string? Mt103Ref { get; set; }

    /// <summary>
    /// PACS.008 message reference.
    /// </summary>
    [JsonPropertyName("pacs008Ref")]
    public string? Pacs008Ref { get; set; }

    /// <summary>
    /// Additional ACK references as key-value pairs.
    /// </summary>
    [JsonPropertyName("additionalAcks")]
    public Dictionary<string, string>? AdditionalAcks { get; set; }
}
