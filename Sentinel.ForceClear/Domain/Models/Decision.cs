using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Security.Cryptography;

namespace Sentinel.ForceClear.Domain.Models;

/// <summary>
/// Classification types for detected suppression
/// </summary>
public enum ClassificationType
{
    Unspecified = 0,
    UnlawfulTrustImpairment = 1,
    BlanketAccountFlag = 2,
    LedgerSuppression = 3,
    UnjustifiedPostingDelay = 4,
    ReviewStallNoBasis = 5
}

/// <summary>
/// Outcome types - only 2 terminal outcomes allowed
/// </summary>
public enum OutcomeType
{
    Unspecified = 0,
    // W7 clarification: "Cleared" is a SUPPRESSION-CLEARANCE decision — it
    // means no force-clear trigger fired (or all clearance actions were
    // ACKed by the bank adapter). It is NOT a settlement/credit confirmation:
    // FundStatus reflects internal-ledger recognition only, and neither
    // outcome asserts beneficiary credit or end-to-end completion.
    Cleared = 1,
    Refusal = 2     // Signed + Attributed + Escalation-ready
}

/// <summary>
/// Fund status based on internal ledger recognition ONLY (W7 clarification:
/// this is the caller-supplied internal-recognition flag restated for the
/// decision record — internal ledger state, never settlement/beneficiary
/// credit evidence).
/// </summary>
public enum FundStatus
{
    Unspecified = 0,
    Received = 1,
    NotReceived = 2,
    Pending = 3
}

/// <summary>
/// Account types
/// </summary>
public enum AccountType
{
    Unspecified = 0,
    Standard = 1,
    LawyerTrust = 2,
    Iolta = 3,
    Escrow = 4,
    Treasury = 5,
    Nostro = 6,
    Vostro = 7
}

/// <summary>
/// Clearance action types
/// </summary>
public enum ClearanceAction
{
    Unspecified = 0,
    RemovePostingBlock = 1,
    RemoveVisibilitySuppression = 2,
    RemoveSpendabilityFlag = 3,
    PostToCustomerLedger = 4,
    SyncOutwardBalanceFeeds = 5
}

/// <summary>
/// Decision record - the core entity for suppression detection decisions
/// </summary>
public class Decision
{
    [JsonPropertyName("id")]
    public string Id { get; set; } = Guid.NewGuid().ToString();

    [JsonPropertyName("eventId")]
    public string EventId { get; set; } = string.Empty;

    [JsonPropertyName("bankName")]
    public string BankName { get; set; } = string.Empty;

    [JsonPropertyName("accountNumber")]
    public string AccountNumber { get; set; } = string.Empty;

    [JsonPropertyName("accountType")]
    public AccountType AccountType { get; set; }

    [JsonPropertyName("koreId")]
    public string KoreId { get; set; } = string.Empty;

    [JsonPropertyName("uetr")]
    public string Uetr { get; set; } = string.Empty;

    [JsonPropertyName("trn")]
    public string Trn { get; set; } = string.Empty;

    [JsonPropertyName("amount")]
    public decimal Amount { get; set; }

    [JsonPropertyName("currency")]
    public string Currency { get; set; } = string.Empty;

    [JsonPropertyName("classification")]
    public ClassificationType Classification { get; set; }

    [JsonPropertyName("outcome")]
    public OutcomeType Outcome { get; set; }

    [JsonPropertyName("fundStatus")]
    public FundStatus FundStatus { get; set; }

    [JsonPropertyName("triggeredRules")]
    public List<string> TriggeredRules { get; set; } = new();

    [JsonPropertyName("requiredActions")]
    public List<ClearanceAction> RequiredActions { get; set; } = new();

    [JsonPropertyName("evidenceIds")]
    public List<string> EvidenceIds { get; set; } = new();

    [JsonPropertyName("clearanceId")]
    public string? ClearanceId { get; set; }

    [JsonPropertyName("refusalRecord")]
    public RefusalRecord? RefusalRecord { get; set; }

    [JsonPropertyName("correlationId")]
    public string CorrelationId { get; set; } = string.Empty;

    [JsonPropertyName("createdAt")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [JsonPropertyName("updatedAt")]
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

    [JsonPropertyName("partitionKey")]
    public string PartitionKey => BankName;

    /// <summary>
    /// Serialize to canonical JSON (stable ordering for hashing)
    /// </summary>
    public string ToCanonicalJson()
    {
        var options = new JsonSerializerOptions
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            WriteIndented = false,
            DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull
        };
        return JsonSerializer.Serialize(this, options);
    }
}

/// <summary>
/// Refusal record - generated when clearance is blocked
/// </summary>
public class RefusalRecord
{
    [JsonPropertyName("refusalId")]
    public string RefusalId { get; set; } = Guid.NewGuid().ToString();

    [JsonPropertyName("decisionMaker")]
    public string DecisionMaker { get; set; } = string.Empty;

    [JsonPropertyName("department")]
    public string Department { get; set; } = string.Empty;

    [JsonPropertyName("legalBasisCitation")]
    public string LegalBasisCitation { get; set; } = string.Empty;

    [JsonPropertyName("duration")]
    public string Duration { get; set; } = string.Empty;

    [JsonPropertyName("scope")]
    public string Scope { get; set; } = string.Empty;

    [JsonPropertyName("regulatoryEscalationReady")]
    public bool RegulatoryEscalationReady { get; set; } = true;

    [JsonPropertyName("refusedAt")]
    public DateTime RefusedAt { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Fund event - incoming event from Service Bus
/// </summary>
public class FundEvent
{
    [JsonPropertyName("eventId")]
    public string EventId { get; set; } = Guid.NewGuid().ToString();

    [JsonPropertyName("bankName")]
    public string BankName { get; set; } = string.Empty;

    [JsonPropertyName("accountNumber")]
    public string AccountNumber { get; set; } = string.Empty;

    [JsonPropertyName("accountType")]
    public AccountType AccountType { get; set; }

    [JsonPropertyName("koreId")]
    public string KoreId { get; set; } = string.Empty;

    [JsonPropertyName("uetr")]
    public string Uetr { get; set; } = string.Empty;

    [JsonPropertyName("trn")]
    public string Trn { get; set; } = string.Empty;

    [JsonPropertyName("amount")]
    public decimal Amount { get; set; }

    [JsonPropertyName("currency")]
    public string Currency { get; set; } = string.Empty;

    [JsonPropertyName("internalLedgerRecognition")]
    public bool InternalLedgerRecognition { get; set; }

    [JsonPropertyName("customerVisible")]
    public bool CustomerVisible { get; set; }

    [JsonPropertyName("posted")]
    public bool Posted { get; set; }

    [JsonPropertyName("spendable")]
    public bool Spendable { get; set; }

    [JsonPropertyName("restrictionFlag")]
    public bool RestrictionFlag { get; set; }

    [JsonPropertyName("restrictionReason")]
    public string RestrictionReason { get; set; } = string.Empty;

    [JsonPropertyName("status")]
    public string Status { get; set; } = string.Empty;

    [JsonPropertyName("legalBasisDocumented")]
    public bool LegalBasisDocumented { get; set; }

    [JsonPropertyName("restrictionAppliedAcrossUnrelatedAccounts")]
    public int RestrictionAppliedAcrossUnrelatedAccounts { get; set; }

    [JsonPropertyName("restrictionAppliedAcrossCustodians")]
    public int RestrictionAppliedAcrossCustodians { get; set; }

    [JsonPropertyName("internalRecognitionTime")]
    public DateTime? InternalRecognitionTime { get; set; }

    [JsonPropertyName("postingTime")]
    public DateTime? PostingTime { get; set; }

    [JsonPropertyName("signalType")]
    public string SignalType { get; set; } = string.Empty;

    [JsonPropertyName("metadata")]
    public Dictionary<string, object> Metadata { get; set; } = new();

    [JsonPropertyName("correlationId")]
    public string CorrelationId { get; set; } = string.Empty;

    [JsonPropertyName("timestamp")]
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Ledger signal - incoming signal from Service Bus
/// </summary>
public class LedgerSignal
{
    [JsonPropertyName("signalId")]
    public string SignalId { get; set; } = Guid.NewGuid().ToString();

    [JsonPropertyName("bankName")]
    public string BankName { get; set; } = string.Empty;

    [JsonPropertyName("accountNumber")]
    public string AccountNumber { get; set; } = string.Empty;

    [JsonPropertyName("signalType")]
    public string SignalType { get; set; } = string.Empty;

    [JsonPropertyName("koreId")]
    public string KoreId { get; set; } = string.Empty;

    [JsonPropertyName("uetr")]
    public string Uetr { get; set; } = string.Empty;

    [JsonPropertyName("trn")]
    public string Trn { get; set; } = string.Empty;

    [JsonPropertyName("amount")]
    public decimal Amount { get; set; }

    [JsonPropertyName("currency")]
    public string Currency { get; set; } = string.Empty;

    [JsonPropertyName("metadata")]
    public Dictionary<string, object> Metadata { get; set; } = new();

    [JsonPropertyName("correlationId")]
    public string CorrelationId { get; set; } = string.Empty;

    [JsonPropertyName("timestamp")]
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Clearance command - outgoing command to bank adapters
/// </summary>
public class ClearanceCommand
{
    [JsonPropertyName("commandId")]
    public string CommandId { get; set; } = Guid.NewGuid().ToString();

    [JsonPropertyName("decisionId")]
    public string DecisionId { get; set; } = string.Empty;

    [JsonPropertyName("bankName")]
    public string BankName { get; set; } = string.Empty;

    [JsonPropertyName("accountNumber")]
    public string AccountNumber { get; set; } = string.Empty;

    [JsonPropertyName("actions")]
    public List<ClearanceAction> Actions { get; set; } = new();

    [JsonPropertyName("lickSignature")]
    public string LickSignature { get; set; } = string.Empty;

    [JsonPropertyName("userApprovalId")]
    public string UserApprovalId { get; set; } = string.Empty;

    [JsonPropertyName("correlationId")]
    public string CorrelationId { get; set; } = string.Empty;

    [JsonPropertyName("createdAt")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Action result from adapter
/// </summary>
public class ActionResult
{
    [JsonPropertyName("action")]
    public ClearanceAction Action { get; set; }

    [JsonPropertyName("success")]
    public bool Success { get; set; }

    [JsonPropertyName("adapterAck")]
    public string AdapterAck { get; set; } = string.Empty;

    [JsonPropertyName("errorMessage")]
    public string? ErrorMessage { get; set; }
}
