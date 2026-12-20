using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities;

/// <summary>
/// Durable recognition epoch — singleton row "current" shared across pods,
/// replacing the per-instance EpochIdentifier.Generate() in the in-memory
/// engines (each pod previously minted its own epoch).
/// </summary>
[Table("RecognitionEpochs")]
public class RecognitionEpochEntity
{
    [Key][MaxLength(32)]
    public string EpochKey { get; set; } = "current";

    [Required][MaxLength(64)]
    public string EpochId { get; set; } = string.Empty;

    [Required][MaxLength(128)]
    public string GenesisHash { get; set; } = string.Empty;

    public DateTime EpochTimestampUtc { get; set; }
    public int EpochSequence { get; set; }

    [MaxLength(32)]
    public string EpochState { get; set; } = "ACTIVE";
}

/// <summary>
/// Vault → GL/bank-account ledger mapping — durable replacement for
/// LedgerMappingEngine._mappings (keyed by VaultId).
/// </summary>
[Table("RecognitionLedgerMappings")]
public class RecognitionLedgerMappingEntity
{
    [Key][MaxLength(64)]
    public string MappingId { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string EpochId { get; set; } = string.Empty;

    [Required][MaxLength(128)]
    public string GenesisHash { get; set; } = string.Empty;

    [Required][MaxLength(128)]
    public string VaultId { get; set; } = string.Empty;

    [MaxLength(256)]
    public string VaultName { get; set; } = string.Empty;

    [MaxLength(64)]
    public string VaultType { get; set; } = string.Empty;

    [MaxLength(128)]
    public string BankAccountId { get; set; } = string.Empty;

    [MaxLength(64)]
    public string BankAccountNumber { get; set; } = string.Empty;

    [MaxLength(256)]
    public string BankAccountName { get; set; } = string.Empty;

    [MaxLength(32)]
    public string BankCode { get; set; } = string.Empty;

    [MaxLength(16)]
    public string BankBic { get; set; } = string.Empty;

    [MaxLength(8)]
    public string BankCountry { get; set; } = string.Empty;

    [MaxLength(32)]
    public string GeneralLedgerCode { get; set; } = string.Empty;

    [MaxLength(256)]
    public string GeneralLedgerName { get; set; } = string.Empty;

    [MaxLength(32)]
    public string GeneralLedgerCategory { get; set; } = string.Empty;

    [MaxLength(8)]
    public string Currency { get; set; } = string.Empty;

    [MaxLength(16)]
    public string MappingStatus { get; set; } = "ACTIVE";

    public DateTime CreatedAtUtc { get; set; }
    public DateTime? LastSyncAtUtc { get; set; }

    [MaxLength(16)]
    public string SyncStatus { get; set; } = "PENDING";

    public string MetadataJson { get; set; } = "{}";
}

/// <summary>
/// Generated ops posting instruction — durable evidence record; the in-memory
/// generator returned instructions without retaining them.
/// </summary>
[Table("RecognitionOpsInstructions")]
public class RecognitionOpsInstructionEntity
{
    [Key][MaxLength(80)]
    public string InstructionId { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string EpochId { get; set; } = string.Empty;

    [Required][MaxLength(128)]
    public string GenesisHash { get; set; } = string.Empty;

    [MaxLength(64)]
    public string OperationType { get; set; } = string.Empty;

    [MaxLength(64)]
    public string SourceLedger { get; set; } = string.Empty;

    [MaxLength(64)]
    public string TargetLedger { get; set; } = string.Empty;

    [MaxLength(128)]
    public string SourceAccount { get; set; } = string.Empty;

    [MaxLength(128)]
    public string TargetAccount { get; set; } = string.Empty;

    [Column(TypeName = "decimal(18,8)")]
    public decimal Amount { get; set; }

    [MaxLength(8)]
    public string CurrencyCode { get; set; } = string.Empty;

    [MaxLength(16)]
    public string ValueDate { get; set; } = string.Empty;

    [MaxLength(64)]
    public string ExecutionPath { get; set; } = string.Empty;

    [MaxLength(64)]
    public string ExecutionFlag { get; set; } = string.Empty;

    [MaxLength(16)]
    public string Priority { get; set; } = "NORMAL";

    [MaxLength(16)]
    public string Status { get; set; } = "PENDING";

    [MaxLength(256)]
    public string ReferenceLine { get; set; } = string.Empty;

    public string NarrativeLine1 { get; set; } = string.Empty;
    public string NarrativeLine2 { get; set; } = string.Empty;
    public string NarrativeLine3 { get; set; } = string.Empty;
    public string NarrativeLine4 { get; set; } = string.Empty;
    public string TechnicianNotes { get; set; } = string.Empty;

    public string RequiredApprovalsJson { get; set; } = "[]";
    public string CompletedApprovalsJson { get; set; } = "[]";

    public DateTime CreatedAtUtc { get; set; }
    public DateTime? ExecutedAtUtc { get; set; }

    [MaxLength(128)]
    public string ExecutedBy { get; set; } = string.Empty;

    public string MetadataJson { get; set; } = "{}";
}

/// <summary>
/// Generated MT-equivalent narrative — durable evidence record; the in-memory
/// generator returned narratives without retaining them.
/// </summary>
[Table("RecognitionMtNarratives")]
public class RecognitionMtNarrativeEntity
{
    [Key][MaxLength(80)]
    public string NarrativeId { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string EpochId { get; set; } = string.Empty;

    [Required][MaxLength(128)]
    public string GenesisHash { get; set; } = string.Empty;

    [MaxLength(16)]
    public string MessageType { get; set; } = string.Empty;

    [MaxLength(64)]
    public string TransactionReference { get; set; } = string.Empty;

    [MaxLength(64)]
    public string RelatedReference { get; set; } = string.Empty;

    [MaxLength(64)]
    public string SenderIdentifier { get; set; } = string.Empty;

    [MaxLength(64)]
    public string ReceiverIdentifier { get; set; } = string.Empty;

    [MaxLength(16)]
    public string ValueDate { get; set; } = string.Empty;

    [MaxLength(8)]
    public string CurrencyCode { get; set; } = string.Empty;

    [Column(TypeName = "decimal(18,8)")]
    public decimal Amount { get; set; }

    public string OrderingParty { get; set; } = string.Empty;

    [MaxLength(64)]
    public string OrderingPartyAccount { get; set; } = string.Empty;

    public string BeneficiaryParty { get; set; } = string.Empty;

    [MaxLength(64)]
    public string BeneficiaryAccount { get; set; } = string.Empty;

    [MaxLength(64)]
    public string IntermediaryIdentifier { get; set; } = string.Empty;

    [MaxLength(128)]
    public string AccountWithInstitution { get; set; } = string.Empty;

    public string NarrativeLinesJson { get; set; } = "[]";

    [MaxLength(16)]
    public string ChargeIndicator { get; set; } = string.Empty;

    public string SenderToReceiverInfo { get; set; } = string.Empty;
    public string RegulatoryReporting { get; set; } = string.Empty;
    public string MessageContent { get; set; } = string.Empty;

    public DateTime GeneratedAtUtc { get; set; }

    public string FieldsJson { get; set; } = "{}";
    public string MetadataJson { get; set; } = "{}";
}
