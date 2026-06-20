using System.Text.Json.Serialization;

namespace KoreNet.Genesis.Models;

/// <summary>
/// Epoch state representing a complete genesis anchor point.
/// Once created, an epoch is immutable - new changes require a new epoch.
/// </summary>
public enum EpochState
{
    PENDING,
    ANCHORED,
    VERIFIED,
    SEALED,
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
    public DateTime? SealedAtUtc { get; set; }
    public string CreatedBy { get; set; } = string.Empty;
    public string? SealedBy { get; set; }
    public string? SealHash { get; set; }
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
    [JsonPropertyName("kore_id")]
    public string KoreId { get; set; } = string.Empty;
    
    [JsonPropertyName("identity_type")]
    public string IdentityType { get; set; } = string.Empty;
    
    [JsonPropertyName("owner_hash")]
    public string OwnerHash { get; set; } = string.Empty;
    
    [JsonPropertyName("created_at_utc")]
    public DateTime CreatedAtUtc { get; set; }
    
    [JsonPropertyName("status")]
    public string Status { get; set; } = "ACTIVE";
    
    [JsonPropertyName("metadata")]
    public Dictionary<string, string> Metadata { get; set; } = new();
}

/// <summary>
/// Vault registry entry for genesis anchoring.
/// </summary>
public class GenesisVaultEntry
{
    [JsonPropertyName("vault_id")]
    public string VaultId { get; set; } = string.Empty;
    
    [JsonPropertyName("vault_name")]
    public string VaultName { get; set; } = string.Empty;
    
    [JsonPropertyName("owner_kore_id")]
    public string OwnerKoreId { get; set; } = string.Empty;
    
    [JsonPropertyName("opening_balance")]
    public decimal OpeningBalance { get; set; }
    
    [JsonPropertyName("currency")]
    public string Currency { get; set; } = "USD";
    
    [JsonPropertyName("created_at_utc")]
    public DateTime CreatedAtUtc { get; set; }
    
    [JsonPropertyName("status")]
    public string Status { get; set; } = "ACTIVE";
    
    [JsonPropertyName("authorized_signers")]
    public List<string> AuthorizedSigners { get; set; } = new();
    
    [JsonPropertyName("metadata")]
    public Dictionary<string, string> Metadata { get; set; } = new();
}

/// <summary>
/// Opening balance entry for genesis anchoring.
/// </summary>
public class GenesisOpeningBalance
{
    [JsonPropertyName("vault_id")]
    public string VaultId { get; set; } = string.Empty;
    
    [JsonPropertyName("account_id")]
    public string AccountId { get; set; } = string.Empty;
    
    [JsonPropertyName("balance")]
    public decimal Balance { get; set; }
    
    [JsonPropertyName("currency")]
    public string Currency { get; set; } = "USD";
    
    [JsonPropertyName("as_of_date_utc")]
    public DateTime AsOfDateUtc { get; set; }
    
    [JsonPropertyName("source_reference")]
    public string SourceReference { get; set; } = string.Empty;
    
    [JsonPropertyName("verification_hash")]
    public string VerificationHash { get; set; } = string.Empty;
}

/// <summary>
/// Ruleset definition for genesis anchoring.
/// </summary>
public class GenesisRuleset
{
    [JsonPropertyName("ruleset_id")]
    public string RulesetId { get; set; } = string.Empty;
    
    [JsonPropertyName("version")]
    public string Version { get; set; } = "1.0.0";
    
    [JsonPropertyName("rules")]
    public List<GenesisRule> Rules { get; set; } = new();
    
    [JsonPropertyName("checksum")]
    public string Checksum { get; set; } = string.Empty;
    
    [JsonPropertyName("effective_from_utc")]
    public DateTime EffectiveFromUtc { get; set; }
}

/// <summary>
/// Individual rule in the genesis ruleset.
/// </summary>
public class GenesisRule
{
    [JsonPropertyName("rule_id")]
    public string RuleId { get; set; } = string.Empty;
    
    [JsonPropertyName("rule_type")]
    public string RuleType { get; set; } = string.Empty;
    
    [JsonPropertyName("description")]
    public string Description { get; set; } = string.Empty;
    
    [JsonPropertyName("parameters")]
    public Dictionary<string, object> Parameters { get; set; } = new();
    
    [JsonPropertyName("is_enforced")]
    public bool IsEnforced { get; set; } = true;
}

/// <summary>
/// Request to seal (create) a new genesis anchor.
/// </summary>
public class SealGenesisRequest
{
    [JsonPropertyName("kore_id_registry")]
    public List<GenesisKoreIdEntry> KoreIdRegistry { get; set; } = new();
    
    [JsonPropertyName("vault_registry")]
    public List<GenesisVaultEntry> VaultRegistry { get; set; } = new();
    
    [JsonPropertyName("opening_balances")]
    public List<GenesisOpeningBalance> OpeningBalances { get; set; } = new();
    
    [JsonPropertyName("ruleset")]
    public GenesisRuleset Ruleset { get; set; } = new();
    
    [JsonPropertyName("created_by")]
    public string CreatedBy { get; set; } = string.Empty;
    
    [JsonPropertyName("correlation_id")]
    public string? CorrelationId { get; set; }
}

/// <summary>
/// Result of genesis anchor sealing.
/// </summary>
public class SealGenesisResult
{
    [JsonPropertyName("success")]
    public bool Success { get; set; }
    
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
    
    [JsonPropertyName("error_code")]
    public string? ErrorCode { get; set; }
    
    [JsonPropertyName("error_message")]
    public string? ErrorMessage { get; set; }
    
    [JsonPropertyName("artifacts")]
    public GenesisAnchorArtifacts? Artifacts { get; set; }
}

/// <summary>
/// Genesis anchor artifacts for offline verification.
/// </summary>
public class GenesisAnchorArtifacts
{
    [JsonPropertyName("anchor_json_path")]
    public string AnchorJsonPath { get; set; } = string.Empty;
    
    [JsonPropertyName("anchor_pdf_path")]
    public string AnchorPdfPath { get; set; } = string.Empty;
    
    [JsonPropertyName("anchor_json_content")]
    public byte[] AnchorJsonContent { get; set; } = Array.Empty<byte>();
    
    [JsonPropertyName("anchor_pdf_content")]
    public byte[] AnchorPdfContent { get; set; } = Array.Empty<byte>();
    
    [JsonPropertyName("verification_instructions")]
    public string VerificationInstructions { get; set; } = string.Empty;
}

/// <summary>
/// Genesis anchor JSON artifact structure for offline verification.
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
/// Result of genesis anchor verification.
/// </summary>
public class VerifyGenesisResult
{
    [JsonPropertyName("is_match")]
    public bool IsMatch { get; set; }
    
    [JsonPropertyName("verification_status")]
    public string VerificationStatus { get; set; } = "UNKNOWN";
    
    [JsonPropertyName("epoch_id")]
    public string EpochId { get; set; } = string.Empty;
    
    [JsonPropertyName("computed_genesis_hash")]
    public string ComputedGenesisHash { get; set; } = string.Empty;
    
    [JsonPropertyName("stored_genesis_hash")]
    public string StoredGenesisHash { get; set; } = string.Empty;
    
    [JsonPropertyName("computed_merkle_root")]
    public string ComputedMerkleRoot { get; set; } = string.Empty;
    
    [JsonPropertyName("stored_merkle_root")]
    public string StoredMerkleRoot { get; set; } = string.Empty;
    
    [JsonPropertyName("ruleset_checksum_match")]
    public bool RulesetChecksumMatch { get; set; }
    
    [JsonPropertyName("kore_id_count_match")]
    public bool KoreIdCountMatch { get; set; }
    
    [JsonPropertyName("vault_count_match")]
    public bool VaultCountMatch { get; set; }
    
    [JsonPropertyName("opening_balance_match")]
    public bool OpeningBalanceMatch { get; set; }
    
    [JsonPropertyName("discrepancies")]
    public List<string> Discrepancies { get; set; } = new();
    
    [JsonPropertyName("verified_at_utc")]
    public DateTime VerifiedAtUtc { get; set; } = DateTime.UtcNow;
}
