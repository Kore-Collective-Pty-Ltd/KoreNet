using System.Text.Json.Serialization;

namespace KoreNetMobileApp.Models;

/// <summary>Ledger a record belongs to — never collapsed into one "ledger" view.</summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum LedgerKind
{
    Unknown = 0,
    CommonLedger,
    ShadowLedger,
    SettlementLedger,
    ReconciliationLedger
}

public sealed class LedgerEntry
{
    [JsonPropertyName("id")] public string Id { get; set; } = string.Empty;
    [JsonPropertyName("koreId")] public string? KoreId { get; set; }
    [JsonPropertyName("ledger")] public LedgerKind Ledger { get; set; } = LedgerKind.Unknown;
    [JsonPropertyName("accountRef")] public string? AccountRef { get; set; }
    [JsonPropertyName("vaultId")] public string? VaultId { get; set; }
    [JsonPropertyName("amount")] public decimal Amount { get; set; }
    [JsonPropertyName("currency")] public string Currency { get; set; } = string.Empty;
    [JsonPropertyName("direction")] public string? Direction { get; set; }
    [JsonPropertyName("status")] public string? Status { get; set; }
    [JsonPropertyName("uetr")] public string? Uetr { get; set; }
    [JsonPropertyName("correlationId")] public string? CorrelationId { get; set; }
    [JsonPropertyName("externalReference")] public string? ExternalReference { get; set; }
    [JsonPropertyName("valueDate")] public DateTimeOffset? ValueDate { get; set; }
    [JsonPropertyName("postedAt")] public DateTimeOffset PostedAt { get; set; }
    [JsonPropertyName("provenance")] public DataProvenance? Provenance { get; set; }
    [JsonPropertyName("transitions")] public List<StatusTransition> Transitions { get; set; } = new();
}

public sealed class KoreAccount
{
    [JsonPropertyName("id")] public string Id { get; set; } = string.Empty;
    [JsonPropertyName("name")] public string Name { get; set; } = string.Empty;
    [JsonPropertyName("accountIdentifier")] public string? AccountIdentifier { get; set; }
    [JsonPropertyName("institution")] public string? Institution { get; set; }
    [JsonPropertyName("currency")] public string Currency { get; set; } = string.Empty;
    [JsonPropertyName("availableBalance")] public decimal? AvailableBalance { get; set; }
    [JsonPropertyName("ledgerBalance")] public decimal? LedgerBalance { get; set; }
    [JsonPropertyName("reservedAmount")] public decimal? ReservedAmount { get; set; }
    [JsonPropertyName("pendingAmount")] public decimal? PendingAmount { get; set; }
    [JsonPropertyName("status")] public string? Status { get; set; }
    [JsonPropertyName("jurisdiction")] public string? Jurisdiction { get; set; }
    [JsonPropertyName("lastReconciledAt")] public DateTimeOffset? LastReconciledAt { get; set; }
    [JsonPropertyName("balanceProvenance")] public DataProvenance? BalanceProvenance { get; set; }
}

public sealed class Beneficiary
{
    [JsonPropertyName("id")] public string Id { get; set; } = string.Empty;
    [JsonPropertyName("displayName")] public string DisplayName { get; set; } = string.Empty;
    [JsonPropertyName("accountIdentifier")] public string? AccountIdentifier { get; set; }
    [JsonPropertyName("bankIdentifier")] public string? BankIdentifier { get; set; }
    [JsonPropertyName("country")] public string? Country { get; set; }
    [JsonPropertyName("currency")] public string? Currency { get; set; }
    [JsonPropertyName("rail")] public string? Rail { get; set; }
    [JsonPropertyName("verified")] public bool Verified { get; set; }
    [JsonPropertyName("requiresApproval")] public bool RequiresApproval { get; set; }
    [JsonPropertyName("coolingOffUntil")] public DateTimeOffset? CoolingOffUntil { get; set; }
    [JsonPropertyName("createdAt")] public DateTimeOffset CreatedAt { get; set; }
}

public sealed class ApprovalItem
{
    [JsonPropertyName("id")] public string Id { get; set; } = string.Empty;
    [JsonPropertyName("subjectType")] public string SubjectType { get; set; } = string.Empty;
    [JsonPropertyName("subjectId")] public string SubjectId { get; set; } = string.Empty;
    [JsonPropertyName("actingEntity")] public string? ActingEntity { get; set; }
    [JsonPropertyName("initiatedBy")] public string? InitiatedBy { get; set; }
    [JsonPropertyName("amount")] public decimal? Amount { get; set; }
    [JsonPropertyName("currency")] public string? Currency { get; set; }
    [JsonPropertyName("beneficiary")] public string? Beneficiary { get; set; }
    [JsonPropertyName("purpose")] public string? Purpose { get; set; }
    [JsonPropertyName("riskSignals")] public List<string> RiskSignals { get; set; } = new();
    [JsonPropertyName("approvalsRecorded")] public int ApprovalsRecorded { get; set; }
    [JsonPropertyName("approvalsRequired")] public int ApprovalsRequired { get; set; }
    [JsonPropertyName("requestedAt")] public DateTimeOffset RequestedAt { get; set; }
    [JsonPropertyName("expiresAt")] public DateTimeOffset? ExpiresAt { get; set; }
}

public sealed class SettlementRecord
{
    [JsonPropertyName("instructionId")] public string InstructionId { get; set; } = string.Empty;
    [JsonPropertyName("settlementId")] public string? SettlementId { get; set; }
    [JsonPropertyName("source")] public string? Source { get; set; }
    [JsonPropertyName("destination")] public string? Destination { get; set; }
    [JsonPropertyName("asset")] public string? Asset { get; set; }
    [JsonPropertyName("amount")] public decimal Amount { get; set; }
    [JsonPropertyName("mechanism")] public string? Mechanism { get; set; }
    [JsonPropertyName("status")] public string? Status { get; set; }
    [JsonPropertyName("uetr")] public string? Uetr { get; set; }
    [JsonPropertyName("evidence")] public DataProvenance? Evidence { get; set; }
    [JsonPropertyName("reconciliationStatus")] public string? ReconciliationStatus { get; set; }
    [JsonPropertyName("transitions")] public List<StatusTransition> Transitions { get; set; } = new();
}

[JsonConverter(typeof(JsonStringEnumConverter))]
public enum ReconciliationState
{
    Unknown = 0,
    Matched,
    Unmatched,
    AmountMismatch,
    DateMismatch,
    ReferenceMismatch,
    MissingConfirmation,
    Duplicate,
    AgedBreak
}

public sealed class ReconciliationRecord
{
    [JsonPropertyName("id")] public string Id { get; set; } = string.Empty;
    [JsonPropertyName("state")] public ReconciliationState State { get; set; } = ReconciliationState.Unknown;
    [JsonPropertyName("confidence")] public double? Confidence { get; set; }
    [JsonPropertyName("uetr")] public string? Uetr { get; set; }
    [JsonPropertyName("correlationId")] public string? CorrelationId { get; set; }
    [JsonPropertyName("externalReference")] public string? ExternalReference { get; set; }
    [JsonPropertyName("ledgerAmount")] public decimal? LedgerAmount { get; set; }
    [JsonPropertyName("statementAmount")] public decimal? StatementAmount { get; set; }
    [JsonPropertyName("currency")] public string? Currency { get; set; }
    [JsonPropertyName("ledgerSource")] public DataProvenance? LedgerSource { get; set; }
    [JsonPropertyName("statementSource")] public DataProvenance? StatementSource { get; set; }
    [JsonPropertyName("openedAt")] public DateTimeOffset OpenedAt { get; set; }
    [JsonPropertyName("resolvedAt")] public DateTimeOffset? ResolvedAt { get; set; }
}

/// <summary>
/// A payment instruction as composed by the user. DraftId is generated once per
/// composer session and derives the idempotency scope — the same draft can be
/// submitted repeatedly (retries, process death, double-tap) and collapse to a
/// single backend instruction. A new draft always gets a new DraftId.
/// </summary>
public sealed record PaymentDraft
{
    public string DraftId { get; init; } = Guid.NewGuid().ToString("N");
    public string FromVaultId { get; init; } = string.Empty;
    public string ToAddress { get; init; } = string.Empty;
    public decimal Amount { get; init; }
    public string Currency { get; init; } = "USD";
    public string PaymentType { get; init; } = "Transfer";
    public string? Purpose { get; init; }
    public string? Reference { get; init; }

    public string IdempotencyScope => $"payment-create:{DraftId}";
}

/// <summary>Evidence split for the payment confirmation view (§16).</summary>
public sealed class PaymentConfirmation
{
    [JsonPropertyName("paymentId")] public string PaymentId { get; set; } = string.Empty;
    [JsonPropertyName("uetr")] public string? Uetr { get; set; }
    [JsonPropertyName("sourceEvidence")] public DataProvenance? SourceEvidence { get; set; }
    [JsonPropertyName("destinationEvidence")] public DataProvenance? DestinationEvidence { get; set; }
    [JsonPropertyName("settlementEvidence")] public DataProvenance? SettlementEvidence { get; set; }
    [JsonPropertyName("reconciliationEvidence")] public DataProvenance? ReconciliationEvidence { get; set; }
}

public sealed class OrganisationContext
{
    [JsonPropertyName("id")] public string Id { get; set; } = string.Empty;
    [JsonPropertyName("legalName")] public string LegalName { get; set; } = string.Empty;
    [JsonPropertyName("shortName")] public string? ShortName { get; set; }
    [JsonPropertyName("kind")] public string? Kind { get; set; }
    [JsonPropertyName("jurisdiction")] public string? Jurisdiction { get; set; }
    [JsonPropertyName("roles")] public List<string> Roles { get; set; } = new();
}

/// <summary>A server-issued document (statement, receipt, evidence pack, certificate).</summary>
public sealed class DocumentDescriptor
{
    [JsonPropertyName("id")] public string Id { get; set; } = string.Empty;
    [JsonPropertyName("name")] public string Name { get; set; } = string.Empty;
    [JsonPropertyName("kind")] public string? Kind { get; set; }
    [JsonPropertyName("subjectRef")] public string? SubjectRef { get; set; }
    [JsonPropertyName("downloadUrl")] public string DownloadUrl { get; set; } = string.Empty;
    [JsonPropertyName("issuedAt")] public DateTimeOffset? IssuedAt { get; set; }
    [JsonPropertyName("authoritative")] public bool Authoritative { get; set; }
    [JsonPropertyName("provenance")] public DataProvenance? Provenance { get; set; }

    [JsonIgnore] public string ProvenanceLabel => ProvenanceDisplay.ToLabel(Provenance);
}
