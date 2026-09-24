using System;
using System.Collections.Generic;
using System.Text.Json.Serialization;

namespace Common.Fabric.Genesis.Anchoring
{
    /// <summary>
    /// Phase 1: Genesis Anchoring Models
    /// Provides immutable anchoring of KoreNet genesis state with cryptographic verification.
    /// </summary>

    /// <summary>
    /// Epoch state representing a complete genesis anchor point.
    /// Once created, an epoch is immutable - new changes require a new epoch.
    /// </summary>
    public enum EpochState
    {
        PENDING,
        ANCHORED,
        VERIFIED,
        SUPERSEDED
    }

    /// <summary>
    /// Genesis anchor record - INSERT-only, append-only table.
    /// New Genesis = New Epoch. Previous epochs are marked SUPERSEDED but never deleted.
    /// </summary>
    public class GenesisAnchorRecord
    {
        public long Id { get; set; }
        public string EpochId { get; set; } = string.Empty;
        public string GenesisHash { get; set; } = string.Empty;
        public string MerkleRoot { get; set; } = string.Empty;
        public string RulesetChecksum { get; set; } = string.Empty;
        public EpochState State { get; set; } = EpochState.PENDING;
        public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
        public DateTime? AnchoredAtUtc { get; set; }
        public string CreatedBy { get; set; } = string.Empty;
        public string CanonicalJson { get; set; } = string.Empty;
        public int KoreIdCount { get; set; }
        public int VaultCount { get; set; }
        public decimal TotalOpeningBalance { get; set; }
        public string OpeningBalanceCurrency { get; set; } = "USD";
        public string? PreviousEpochId { get; set; }
        public string? PreviousGenesisHash { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public string LickTimestamp { get; set; } = string.Empty;
    }

    /// <summary>
    /// KoreID registry entry for genesis anchoring.
    /// </summary>
    public class GenesisKoreIdEntry
    {
        public string KoreId { get; set; } = string.Empty;
        public string IdentityType { get; set; } = string.Empty;
        public string OwnerHash { get; set; } = string.Empty;
        public DateTime CreatedAtUtc { get; set; }
        public string Status { get; set; } = "ACTIVE";
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Vault registry entry for genesis anchoring.
    /// </summary>
    public class GenesisVaultEntry
    {
        public string VaultId { get; set; } = string.Empty;
        public string VaultName { get; set; } = string.Empty;
        public string OwnerKoreId { get; set; } = string.Empty;
        public decimal OpeningBalance { get; set; }
        public string Currency { get; set; } = "USD";
        public DateTime CreatedAtUtc { get; set; }
        public string Status { get; set; } = "ACTIVE";
        public List<string> AuthorizedSigners { get; set; } = new();
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Opening balance entry for genesis anchoring.
    /// </summary>
    public class GenesisOpeningBalance
    {
        public string VaultId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public string Currency { get; set; } = "USD";
        public DateTime AsOfDateUtc { get; set; }
        public string SourceReference { get; set; } = string.Empty;
        public string VerificationHash { get; set; } = string.Empty;
    }

    /// <summary>
    /// Ruleset definition for genesis anchoring.
    /// </summary>
    public class GenesisRuleset
    {
        public string RulesetId { get; set; } = string.Empty;
        public string Version { get; set; } = "1.0.0";
        public List<GenesisRule> Rules { get; set; } = new();
        public string Checksum { get; set; } = string.Empty;
        public DateTime EffectiveFromUtc { get; set; }
    }

    /// <summary>
    /// Individual rule in the genesis ruleset.
    /// </summary>
    public class GenesisRule
    {
        public string RuleId { get; set; } = string.Empty;
        public string RuleType { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public Dictionary<string, object> Parameters { get; set; } = new();
        public bool IsEnforced { get; set; } = true;
    }

    /// <summary>
    /// Request to create a new genesis anchor.
    /// </summary>
    public class CreateGenesisAnchorRequest
    {
        public List<GenesisKoreIdEntry> KoreIdRegistry { get; set; } = new();
        public List<GenesisVaultEntry> VaultRegistry { get; set; } = new();
        public List<GenesisOpeningBalance> OpeningBalances { get; set; } = new();
        public GenesisRuleset Ruleset { get; set; } = new();
        public string CreatedBy { get; set; } = string.Empty;
        public string? CorrelationId { get; set; }
    }

    /// <summary>
    /// Result of genesis anchor creation.
    /// </summary>
    public class CreateGenesisAnchorResult
    {
        public bool Success { get; set; }
        public string EpochId { get; set; } = string.Empty;
        public string GenesisHash { get; set; } = string.Empty;
        public string MerkleRoot { get; set; } = string.Empty;
        public string RulesetChecksum { get; set; } = string.Empty;
        public DateTime AnchoredAtUtc { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
        public GenesisAnchorArtifacts? Artifacts { get; set; }
    }

    /// <summary>
    /// Genesis anchor artifacts for offline verification.
    /// </summary>
    public class GenesisAnchorArtifacts
    {
        public string AnchorJsonPath { get; set; } = string.Empty;
        public string AnchorPdfPath { get; set; } = string.Empty;
        public byte[] AnchorJsonContent { get; set; } = Array.Empty<byte>();
        public byte[] AnchorPdfContent { get; set; } = Array.Empty<byte>();
        public string VerificationInstructions { get; set; } = string.Empty;
    }

    /// <summary>
    /// Genesis anchor JSON artifact structure.
    /// </summary>
    public class GenesisAnchorJson
    {
        [JsonPropertyName("epoch_id")]
        public string EpochId { get; set; } = string.Empty;

        [JsonPropertyName("genesis_hash")]
        public string GenesisHash { get; set; } = string.Empty;

        [JsonPropertyName("merkle_root")]
        public string MerkleRoot { get; set; } = string.Empty;

        [JsonPropertyName("ruleset_checksum")]
        public string RulesetChecksum { get; set; } = string.Empty;

        [JsonPropertyName("anchored_at_utc")]
        public DateTime AnchoredAtUtc { get; set; }

        [JsonPropertyName("kore_id_count")]
        public int KoreIdCount { get; set; }

        [JsonPropertyName("vault_count")]
        public int VaultCount { get; set; }

        [JsonPropertyName("total_opening_balance")]
        public decimal TotalOpeningBalance { get; set; }

        [JsonPropertyName("opening_balance_currency")]
        public string OpeningBalanceCurrency { get; set; } = "USD";

        [JsonPropertyName("previous_epoch_id")]
        public string? PreviousEpochId { get; set; }

        [JsonPropertyName("previous_genesis_hash")]
        public string? PreviousGenesisHash { get; set; }

        [JsonPropertyName("kore_id_registry")]
        public List<GenesisKoreIdEntry> KoreIdRegistry { get; set; } = new();

        [JsonPropertyName("vault_registry")]
        public List<GenesisVaultEntry> VaultRegistry { get; set; } = new();

        [JsonPropertyName("opening_balances")]
        public List<GenesisOpeningBalance> OpeningBalances { get; set; } = new();

        [JsonPropertyName("ruleset")]
        public GenesisRuleset Ruleset { get; set; } = new();

        [JsonPropertyName("merkle_tree")]
        public MerkleTreeStructure MerkleTree { get; set; } = new();

        [JsonPropertyName("lick_signature")]
        public string LickSignature { get; set; } = string.Empty;

        [JsonPropertyName("lick_timestamp")]
        public string LickTimestamp { get; set; } = string.Empty;

        [JsonPropertyName("verification_instructions")]
        public string VerificationInstructions { get; set; } = string.Empty;
    }

    /// <summary>
    /// Merkle tree structure for genesis verification.
    /// </summary>
    public class MerkleTreeStructure
    {
        public string Root { get; set; } = string.Empty;
        public int Depth { get; set; }
        public int LeafCount { get; set; }
        public List<MerkleTreeNode> Nodes { get; set; } = new();
    }

    /// <summary>
    /// Individual node in the Merkle tree.
    /// </summary>
    public class MerkleTreeNode
    {
        public string Hash { get; set; } = string.Empty;
        public int Level { get; set; }
        public int Index { get; set; }
        public string? LeftChildHash { get; set; }
        public string? RightChildHash { get; set; }
        public string? DataType { get; set; }
        public string? DataId { get; set; }
    }

    /// <summary>
    /// Request to verify a genesis anchor.
    /// </summary>
    public class VerifyGenesisAnchorRequest
    {
        public string EpochId { get; set; } = string.Empty;
        public string? GenesisHash { get; set; }
        public string? AnchorJsonPath { get; set; }
        public byte[]? AnchorJsonContent { get; set; }
    }

    /// <summary>
    /// Result of genesis anchor verification.
    /// </summary>
    public class VerifyGenesisAnchorResult
    {
        public bool IsMatch { get; set; }
        public string VerificationStatus { get; set; } = "UNKNOWN";
        public string EpochId { get; set; } = string.Empty;
        public string ComputedGenesisHash { get; set; } = string.Empty;
        public string StoredGenesisHash { get; set; } = string.Empty;
        public string ComputedMerkleRoot { get; set; } = string.Empty;
        public string StoredMerkleRoot { get; set; } = string.Empty;
        public bool RulesetChecksumMatch { get; set; }
        public bool KoreIdCountMatch { get; set; }
        public bool VaultCountMatch { get; set; }
        public bool OpeningBalanceMatch { get; set; }
        public List<string> Discrepancies { get; set; } = new();
        public DateTime VerifiedAtUtc { get; set; } = DateTime.UtcNow;
    }

    /// <summary>
    /// Audit log entry for genesis operations.
    /// </summary>
    public class GenesisAuditLogEntry
    {
        public long Id { get; set; }
        public string AuditId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public string OperationType { get; set; } = string.Empty;
        public string OperatorId { get; set; } = string.Empty;
        public DateTime TimestampUtc { get; set; } = DateTime.UtcNow;
        public string Details { get; set; } = string.Empty;
        public string Hash { get; set; } = string.Empty;
        public string? PreviousAuditHash { get; set; }
    }
}
