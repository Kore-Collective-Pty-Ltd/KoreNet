using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    /// <summary>
    /// System Clearance Certificate (SCC) Entity
    /// Issued when PATCH_GAPA_FINAL_RELEASE returns terminal success with all conditions met:
    /// - governance=RELEASED, attribution=CUSTOMER_AVAILABLE, posting=POSTED_REALTIME
    /// - acknowledgement=ACKNOWLEDGED, fundState.visible=true, available=true, spendable=true
    /// - constraints.utilisationCap=NONE, complianceHold=NONE, creditAuthority=SATISFIED
    /// 
    /// This entity is IMMUTABLE - no update/delete operations are permitted.
    /// Version: 7.7.77.7.7
    /// </summary>
    [Table("system_clearance_certificates")]
    public class SystemClearanceCertificateEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>
        /// Deterministic certificate ID: SCC-GAPA-{base32(sha256(globalOperationId|ledgerId|accountId|issuedAt))}
        /// </summary>
        [Required]
        [Column("certificate_id")]
        [MaxLength(100)]
        public string CertificateId { get; set; } = string.Empty;

        [Required]
        [Column("global_operation_id")]
        [MaxLength(100)]
        public string GlobalOperationId { get; set; } = string.Empty;

        [Required]
        [Column("ledger_id")]
        [MaxLength(100)]
        public string LedgerId { get; set; } = string.Empty;

        [Required]
        [Column("account_id")]
        [MaxLength(100)]
        public string AccountId { get; set; } = string.Empty;

        [Column("vault_id")]
        [MaxLength(34)]
        public string? VaultId { get; set; }

        [Column("kore_id")]
        [MaxLength(34)]
        public string? KoreId { get; set; }

        [Column("uetr")]
        [MaxLength(36)]
        public string? Uetr { get; set; }

        [Column("currency")]
        [MaxLength(10)]
        public string? Currency { get; set; }

        [Column("region")]
        [MaxLength(50)]
        public string? Region { get; set; }

        [Column("correspondent")]
        [MaxLength(100)]
        public string? Correspondent { get; set; }

        [Required]
        [Column("idempotency_key")]
        [MaxLength(100)]
        public string IdempotencyKey { get; set; } = string.Empty;

        [Required]
        [Column("governance_status")]
        [MaxLength(50)]
        public string GovernanceStatus { get; set; } = "RELEASED";

        [Required]
        [Column("attribution_status")]
        [MaxLength(50)]
        public string AttributionStatus { get; set; } = "CUSTOMER_AVAILABLE";

        [Required]
        [Column("posting_status")]
        [MaxLength(50)]
        public string PostingStatus { get; set; } = "POSTED_REALTIME";

        [Required]
        [Column("acknowledgement_status")]
        [MaxLength(50)]
        public string AcknowledgementStatus { get; set; } = "ACKNOWLEDGED";

        [Required]
        [Column("fund_state_visible")]
        public bool FundStateVisible { get; set; } = true;

        [Required]
        [Column("fund_state_available")]
        public bool FundStateAvailable { get; set; } = true;

        [Required]
        [Column("fund_state_spendable")]
        public bool FundStateSpendable { get; set; } = true;

        [Required]
        [Column("utilisation_cap")]
        [MaxLength(50)]
        public string UtilisationCap { get; set; } = "NONE";

        [Required]
        [Column("compliance_hold")]
        [MaxLength(50)]
        public string ComplianceHold { get; set; } = "NONE";

        [Required]
        [Column("credit_authority")]
        [MaxLength(50)]
        public string CreditAuthority { get; set; } = "SATISFIED";

        [Required]
        [Column("evidence_pack_hash")]
        [MaxLength(128)]
        public string EvidencePackHash { get; set; } = string.Empty;

        [Required]
        [Column("ledger_snapshot_hash")]
        [MaxLength(128)]
        public string LedgerSnapshotHash { get; set; } = string.Empty;

        [Required]
        [Column("ops_ack_hash")]
        [MaxLength(128)]
        public string OpsAckHash { get; set; } = string.Empty;

        [Required]
        [Column("final_confirmation_hash")]
        [MaxLength(128)]
        public string FinalConfirmationHash { get; set; } = string.Empty;

        [Required]
        [Column("system_signature")]
        [MaxLength(512)]
        public string SystemSignature { get; set; } = string.Empty;

        [Required]
        [Column("lick_signature")]
        [MaxLength(512)]
        public string LickSignature { get; set; } = string.Empty;

        [Required]
        [Column("sentinel_signature")]
        [MaxLength(512)]
        public string SentinelSignature { get; set; } = string.Empty;

        [Required]
        [Column("sealed")]
        public bool Sealed { get; set; } = true;

        [Required]
        [Column("sealed_at")]
        public DateTime SealedAt { get; set; }

        [Required]
        [Column("seal_method")]
        [MaxLength(50)]
        public string SealMethod { get; set; } = "HASH_CHAIN";

        [Column("evidence_pack_id")]
        [MaxLength(100)]
        public string? EvidencePackId { get; set; }

        [Column("evidence_pack_json")]
        public string? EvidencePackJson { get; set; }

        [Column("ledger_snapshot_json")]
        public string? LedgerSnapshotJson { get; set; }

        [Column("ops_ack_json")]
        public string? OpsAckJson { get; set; }

        [Column("canonical_json")]
        public string? CanonicalJson { get; set; }

        [Column("anchor_enabled")]
        public bool AnchorEnabled { get; set; } = false;

        [Column("anchor_tx_id")]
        [MaxLength(100)]
        public string? AnchorTxId { get; set; }

        [Column("anchor_block_ref")]
        [MaxLength(100)]
        public string? AnchorBlockRef { get; set; }

        [Column("anchor_network")]
        [MaxLength(50)]
        public string? AnchorNetwork { get; set; }

        [Column("anchor_timestamp")]
        public DateTime? AnchorTimestamp { get; set; }

        [Column("anchor_certificate_json")]
        public string? AnchorCertificateJson { get; set; }

        [Column("w3c_vc_json")]
        public string? W3cVcJson { get; set; }

        [Column("jws_detached")]
        public string? JwsDetached { get; set; }

        [Column("trace_id")]
        [MaxLength(100)]
        public string? TraceId { get; set; }

        [Column("directive_id")]
        [MaxLength(100)]
        public string? DirectiveId { get; set; }

        [Column("metadata")]
        public string? Metadata { get; set; }

        [Required]
        [Column("issued_at")]
        public DateTime IssuedAt { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("invalidated")]
        public bool Invalidated { get; set; } = false;

        [Column("invalidation_record_id")]
        public Guid? InvalidationRecordId { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }

    /// <summary>
    /// Terminal success state required for SCC issuance
    /// </summary>
    public class GapaTerminalSuccessState
    {
        public string GovernanceStatus { get; set; } = "RELEASED";
        public string AttributionStatus { get; set; } = "CUSTOMER_AVAILABLE";
        public string PostingStatus { get; set; } = "POSTED_REALTIME";
        public string AcknowledgementStatus { get; set; } = "ACKNOWLEDGED";
        public bool FundStateVisible { get; set; } = true;
        public bool FundStateAvailable { get; set; } = true;
        public bool FundStateSpendable { get; set; } = true;
        public string UtilisationCap { get; set; } = "NONE";
        public string ComplianceHold { get; set; } = "NONE";
        public string CreditAuthority { get; set; } = "SATISFIED";

        public bool IsTerminalSuccess()
        {
            return GovernanceStatus == "RELEASED" &&
                   AttributionStatus == "CUSTOMER_AVAILABLE" &&
                   PostingStatus == "POSTED_REALTIME" &&
                   AcknowledgementStatus == "ACKNOWLEDGED" &&
                   FundStateVisible &&
                   FundStateAvailable &&
                   FundStateSpendable &&
                   UtilisationCap == "NONE" &&
                   ComplianceHold == "NONE" &&
                   CreditAuthority == "SATISFIED";
        }
    }

    /// <summary>
    /// SCC issuance request
    /// </summary>
    public class SccIssuanceRequest
    {
        public string GlobalOperationId { get; set; } = string.Empty;
        public string LedgerId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public string? VaultId { get; set; }
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public string? Currency { get; set; }
        public string? Region { get; set; }
        public string? Correspondent { get; set; }
        public GapaTerminalSuccessState TerminalState { get; set; } = new();
        public string? EvidencePackJson { get; set; }
        public string? LedgerSnapshotJson { get; set; }
        public string? OpsAckJson { get; set; }
        public string? DirectiveId { get; set; }
        public string? TraceId { get; set; }
        public bool EnableChainAnchor { get; set; } = false;
    }

    /// <summary>
    /// SCC issuance result
    /// </summary>
    public class SccIssuanceResult
    {
        public bool Success { get; set; }
        public string CertificateId { get; set; } = string.Empty;
        public string GlobalOperationId { get; set; } = string.Empty;
        public string IdempotencyKey { get; set; } = string.Empty;
        public string FinalConfirmationHash { get; set; } = string.Empty;
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
        public bool AlreadyIssued { get; set; }
        public SystemClearanceCertificateEntity? Certificate { get; set; }
        public DateTime IssuedAt { get; set; }
        public string? TraceId { get; set; }
    }

    /// <summary>
    /// SCC verification result
    /// </summary>
    public class SccVerificationResult
    {
        public bool Valid { get; set; }
        public string CertificateId { get; set; } = string.Empty;
        public bool SystemSignatureValid { get; set; }
        public bool LickSignatureValid { get; set; }
        public bool SentinelSignatureValid { get; set; }
        public bool HashChainValid { get; set; }
        public bool Sealed { get; set; }
        public bool Invalidated { get; set; }
        public string? InvalidationReason { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime VerifiedAt { get; set; }
    }
}
