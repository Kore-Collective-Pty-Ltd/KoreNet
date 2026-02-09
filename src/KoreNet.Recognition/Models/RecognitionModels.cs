using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using System.Text.Json.Serialization;
using System.Security.Cryptography;

namespace KoreNet.Recognition.Models
{
    /// <summary>
    /// Epoch identifier for operational artefacts.
    /// References the genesis state of the recognition engine.
    /// Version: 7.7.7
    /// </summary>
    public class EpochIdentifier
    {
        [Required]
        public string EpochId { get; set; } = string.Empty;

        [Required]
        public string GenesisHash { get; set; } = string.Empty;

        public DateTime EpochTimestamp { get; set; } = DateTime.UtcNow;

        public int EpochSequence { get; set; }

        public string EpochState { get; set; } = "ACTIVE";

        public static EpochIdentifier Generate()
        {
            var timestamp = DateTime.UtcNow;
            var epochId = $"EPOCH-{timestamp:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpper()}";
            var genesisHash = ComputeGenesisHash(epochId, timestamp);

            return new EpochIdentifier
            {
                EpochId = epochId,
                GenesisHash = genesisHash,
                EpochTimestamp = timestamp,
                EpochSequence = 1,
                EpochState = "ACTIVE"
            };
        }

        private static string ComputeGenesisHash(string epochId, DateTime timestamp)
        {
            using var sha256 = System.Security.Cryptography.SHA256.Create();
            var data = $"{epochId}|{timestamp:O}|KORENET_RECOGNITION_ENGINE_V7";
            var hash = sha256.ComputeHash(System.Text.Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hash);
        }
    }

    /// <summary>
    /// Ledger mapping entry linking Vault to Bank Account to General Ledger.
    /// Bank-neutral operational format.
    /// </summary>
    public class LedgerMappingEntry
    {
        [Required]
        public string MappingId { get; set; } = string.Empty;

        [Required]
        public string EpochId { get; set; } = string.Empty;

        [Required]
        public string GenesisHash { get; set; } = string.Empty;

        [Required]
        public string VaultId { get; set; } = string.Empty;

        public string VaultName { get; set; } = string.Empty;

        public string VaultType { get; set; } = string.Empty;

        [Required]
        public string BankAccountId { get; set; } = string.Empty;

        public string BankAccountNumber { get; set; } = string.Empty;

        public string BankAccountName { get; set; } = string.Empty;

        public string BankCode { get; set; } = string.Empty;

        public string BankBic { get; set; } = string.Empty;

        public string BankCountry { get; set; } = string.Empty;

        [Required]
        public string GeneralLedgerCode { get; set; } = string.Empty;

        public string GeneralLedgerName { get; set; } = string.Empty;

        public string GeneralLedgerCategory { get; set; } = string.Empty;

        public string Currency { get; set; } = string.Empty;

        public string MappingStatus { get; set; } = "ACTIVE";

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime? LastSyncAt { get; set; }

        public string SyncStatus { get; set; } = "PENDING";

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Posting instruction in ops language only.
    /// No financial or regulatory terminology.
    /// </summary>
    public class OpsPostingInstruction
    {
        [Required]
        public string InstructionId { get; set; } = string.Empty;

        [Required]
        public string EpochId { get; set; } = string.Empty;

        [Required]
        public string GenesisHash { get; set; } = string.Empty;

        [Required]
        public string OperationType { get; set; } = string.Empty;

        [Required]
        public string SourceLedger { get; set; } = string.Empty;

        [Required]
        public string TargetLedger { get; set; } = string.Empty;

        public string SourceAccount { get; set; } = string.Empty;

        public string TargetAccount { get; set; } = string.Empty;

        public decimal Amount { get; set; }

        public string CurrencyCode { get; set; } = string.Empty;

        public string ValueDate { get; set; } = string.Empty;

        public string ExecutionPath { get; set; } = string.Empty;

        public string ExecutionFlag { get; set; } = string.Empty;

        public string Priority { get; set; } = "NORMAL";

        public string Status { get; set; } = "PENDING";

        public string ReferenceLine { get; set; } = string.Empty;

        public string NarrativeLine1 { get; set; } = string.Empty;

        public string NarrativeLine2 { get; set; } = string.Empty;

        public string NarrativeLine3 { get; set; } = string.Empty;

        public string NarrativeLine4 { get; set; } = string.Empty;

        public string TechnicianNotes { get; set; } = string.Empty;

        public List<string> RequiredApprovals { get; set; } = new();

        public List<string> CompletedApprovals { get; set; } = new();

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime? ExecutedAt { get; set; }

        public string ExecutedBy { get; set; } = string.Empty;

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Operation types for posting instructions.
    /// Uses ops language only - no financial terminology.
    /// </summary>
    public static class OpsOperationType
    {
        public const string CREDIT_ENTRY = "CREDIT_ENTRY";
        public const string DEBIT_ENTRY = "DEBIT_ENTRY";
        public const string TRANSFER_INTERNAL = "TRANSFER_INTERNAL";
        public const string TRANSFER_EXTERNAL = "TRANSFER_EXTERNAL";
        public const string SUSPENSE_RELEASE = "SUSPENSE_RELEASE";
        public const string MIRROR_CLOSE = "MIRROR_CLOSE";
        public const string NOSTRO_RELEASE = "NOSTRO_RELEASE";
        public const string VOSTRO_RELEASE = "VOSTRO_RELEASE";
        public const string JOURNAL_ENTRY = "JOURNAL_ENTRY";
        public const string REVERSAL_ENTRY = "REVERSAL_ENTRY";
    }

    /// <summary>
    /// Execution paths for posting instructions.
    /// </summary>
    public static class OpsExecutionPath
    {
        public const string TREASURY_DIRECT = "TREASURY_DIRECT";
        public const string INTERNAL_JOURNAL = "INTERNAL_JOURNAL";
        public const string NOSTRO_VOSTRO = "NOSTRO_VOSTRO";
        public const string MANUAL_POSTING = "MANUAL_POSTING";
        public const string AUTO_POSTING = "AUTO_POSTING";
        public const string BATCH_POSTING = "BATCH_POSTING";
    }

    /// <summary>
    /// Execution flags for posting instructions.
    /// </summary>
    public static class OpsExecutionFlag
    {
        public const string AUTO_EXECUTE = "AUTO_EXECUTE";
        public const string APPROVAL_REQUIRED = "APPROVAL_REQUIRED";
        public const string DUAL_CONTROL = "DUAL_CONTROL";
        public const string MANUAL_ONLY = "MANUAL_ONLY";
        public const string HOLD_FOR_VALUE = "HOLD_FOR_VALUE";
        public const string IMMEDIATE = "IMMEDIATE";
    }

    /// <summary>
    /// MT-equivalent narrative structure.
    /// Interpretive format for bank technicians.
    /// </summary>
    public class MtEquivalentNarrative
    {
        [Required]
        public string NarrativeId { get; set; } = string.Empty;

        [Required]
        public string EpochId { get; set; } = string.Empty;

        [Required]
        public string GenesisHash { get; set; } = string.Empty;

        [Required]
        public string MessageType { get; set; } = string.Empty;

        public string TransactionReference { get; set; } = string.Empty;

        public string RelatedReference { get; set; } = string.Empty;

        public string SenderIdentifier { get; set; } = string.Empty;

        public string ReceiverIdentifier { get; set; } = string.Empty;

        public string ValueDate { get; set; } = string.Empty;

        public string CurrencyCode { get; set; } = string.Empty;

        public decimal Amount { get; set; }

        public string OrderingParty { get; set; } = string.Empty;

        public string OrderingPartyAccount { get; set; } = string.Empty;

        public string BeneficiaryParty { get; set; } = string.Empty;

        public string BeneficiaryAccount { get; set; } = string.Empty;

        public string IntermediaryIdentifier { get; set; } = string.Empty;

        public string AccountWithInstitution { get; set; } = string.Empty;

        public List<string> NarrativeLines { get; set; } = new();

        public string ChargeIndicator { get; set; } = string.Empty;

        public string SenderToReceiverInfo { get; set; } = string.Empty;

        public string RegulatoryReporting { get; set; } = string.Empty;

        public string MessageContent { get; set; } = string.Empty;

        public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;

        public Dictionary<string, string> Fields { get; set; } = new();

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    /// <summary>
    /// MT message types supported by the narrative generator.
    /// </summary>
    public static class MtMessageType
    {
        public const string MT103_STYLE = "MT103_STYLE";
        public const string MT910_STYLE = "MT910_STYLE";
        public const string MT199_STYLE = "MT199_STYLE";
        public const string MT202_STYLE = "MT202_STYLE";
    }

    /// <summary>
    /// Technician pack containing all operational artefacts.
    /// </summary>
    public class TechnicianPack
    {
        [Required]
        public string PackId { get; set; } = string.Empty;

        [Required]
        public string EpochId { get; set; } = string.Empty;

        [Required]
        public string GenesisHash { get; set; } = string.Empty;

        public string PackType { get; set; } = "STANDARD";

        public string OperationReference { get; set; } = string.Empty;

        public List<OpsPostingInstruction> PostingInstructions { get; set; } = new();

        public List<LedgerMappingEntry> LedgerMappings { get; set; } = new();

        public List<MtEquivalentNarrative> Narratives { get; set; } = new();

        public string RunbookContent { get; set; } = string.Empty;

        public string PostingInstructionsPdf { get; set; } = string.Empty;

        public string LedgerMapCsv { get; set; } = string.Empty;

        public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;

        public string GeneratedBy { get; set; } = string.Empty;

        public string Status { get; set; } = "GENERATED";

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Request to generate a technician pack.
    /// </summary>
    public class TechnicianPackRequest
    {
        public string OperationReference { get; set; } = string.Empty;

        public string VaultId { get; set; } = string.Empty;

        public string BankAccountId { get; set; } = string.Empty;

        public string Currency { get; set; } = string.Empty;

        public decimal Amount { get; set; }

        public string BeneficiaryName { get; set; } = string.Empty;

        public string BeneficiaryAccount { get; set; } = string.Empty;

        public string BeneficiaryBankBic { get; set; } = string.Empty;

        public string BeneficiaryCountry { get; set; } = string.Empty;

        public string RemittanceInfo { get; set; } = string.Empty;

        public bool IncludeMt103Narrative { get; set; } = true;

        public bool IncludeMt910Narrative { get; set; } = true;

        public bool GeneratePdf { get; set; } = true;

        public bool GenerateCsv { get; set; } = true;

        public bool GenerateRunbook { get; set; } = true;

        public Dictionary<string, string> AdditionalFields { get; set; } = new();
    }

    /// <summary>
    /// Result of technician pack generation.
    /// </summary>
    public class TechnicianPackResult
    {
        public bool Success { get; set; }

        public string PackId { get; set; } = string.Empty;

        public string EpochId { get; set; } = string.Empty;

        public string GenesisHash { get; set; } = string.Empty;

        public TechnicianPack? Pack { get; set; }

        public string? ErrorCode { get; set; }

        public string? ErrorMessage { get; set; }

        public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    }
}
