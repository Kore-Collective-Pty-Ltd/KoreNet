using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.LedgerAssertion
{
    /// <summary>
    /// Treasury Override Posting Entity - Tracks treasury-side credit assertions
    /// when bank posting is delayed or suppressed.
    /// 
    /// Implements KoreNet Treasury Credit Assertion with LICK signing.
    /// Bank posting becomes reconciliation only after treasury assertion.
    /// 
    /// Version: 7.7.7
    /// </summary>
    [Table("treasury_override_posting", Schema = "treasury")]
    [Index(nameof(LedgerTruthEventId))]
    [Index(nameof(KoreId))]
    [Index(nameof(VaultId))]
    [Index(nameof(AssertionStatus))]
    [Index(nameof(AssertedAt))]
    [Index(nameof(BankSwift))]
    public class TreasuryOverridePostingEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Reference to the ledger truth event</summary>
        [Column("ledger_truth_event_id")]
        public Guid? LedgerTruthEventId { get; set; }

        /// <summary>KoreNet transaction identifier</summary>
        [Required]
        [Column("kore_id")]
        [MaxLength(100)]
        public string KoreId { get; set; } = string.Empty;

        /// <summary>Universal End-to-End Transaction Reference</summary>
        [Column("uetr")]
        public Guid? Uetr { get; set; }

        /// <summary>Source vault ID</summary>
        [Required]
        [Column("vault_id")]
        [MaxLength(100)]
        public string VaultId { get; set; } = string.Empty;

        /// <summary>Target vault ID (if vault-to-vault)</summary>
        [Column("target_vault_id")]
        [MaxLength(100)]
        public string? TargetVaultId { get; set; }

        /// <summary>Bank SWIFT/BIC code</summary>
        [Required]
        [Column("bank_swift")]
        [MaxLength(11)]
        public string BankSwift { get; set; } = string.Empty;

        /// <summary>Bank name</summary>
        [Column("bank_name")]
        [MaxLength(255)]
        public string? BankName { get; set; }

        /// <summary>Assertion type: CREDIT_ASSERTION, SPEND_AUTHORITY, LIQUIDITY_ROUTING, SETTLEMENT_CONTINUATION</summary>
        [Required]
        [Column("assertion_type")]
        [MaxLength(50)]
        public string AssertionType { get; set; } = "CREDIT_ASSERTION";

        /// <summary>Assertion status: INITIATED, ASSERTED, CONFIRMED, RELEASED, RECONCILED, WITHDRAWN</summary>
        [Required]
        [Column("assertion_status")]
        [MaxLength(30)]
        public string AssertionStatus { get; set; } = "INITIATED";

        /// <summary>Amount being asserted</summary>
        [Required]
        [Column("amount")]
        [Precision(38, 4)]
        public decimal Amount { get; set; }

        /// <summary>Currency code (ISO 4217)</summary>
        [Required]
        [Column("currency")]
        [MaxLength(3)]
        public string Currency { get; set; } = string.Empty;

        /// <summary>Value date for the assertion</summary>
        [Column("value_date")]
        public DateTime? ValueDate { get; set; }

        /// <summary>Beneficiary account number</summary>
        [Column("beneficiary_account")]
        [MaxLength(50)]
        public string? BeneficiaryAccount { get; set; }

        /// <summary>Beneficiary name</summary>
        [Column("beneficiary_name")]
        [MaxLength(255)]
        public string? BeneficiaryName { get; set; }

        /// <summary>Beneficiary bank SWIFT</summary>
        [Column("beneficiary_bank_swift")]
        [MaxLength(11)]
        public string? BeneficiaryBankSwift { get; set; }

        /// <summary>When assertion was initiated</summary>
        [Required]
        [Column("initiated_at")]
        public DateTime InitiatedAt { get; set; }

        /// <summary>When assertion was confirmed</summary>
        [Column("asserted_at")]
        public DateTime? AssertedAt { get; set; }

        /// <summary>When funds were released</summary>
        [Column("released_at")]
        public DateTime? ReleasedAt { get; set; }

        /// <summary>When bank reconciliation completed</summary>
        [Column("reconciled_at")]
        public DateTime? ReconciledAt { get; set; }

        /// <summary>Treasury assertion reference</summary>
        [Column("assertion_reference")]
        [MaxLength(100)]
        public string? AssertionReference { get; set; }

        /// <summary>Internal MT910 reference (if generated)</summary>
        [Column("internal_mt910_reference")]
        [MaxLength(100)]
        public string? InternalMT910Reference { get; set; }

        /// <summary>Internal CAMT reference (if generated)</summary>
        [Column("internal_camt_reference")]
        [MaxLength(100)]
        public string? InternalCAMTReference { get; set; }

        /// <summary>LICK signature for assertion</summary>
        [Column("lick_signature")]
        [MaxLength(512)]
        public string? LickSignature { get; set; }

        /// <summary>LICK timestamp</summary>
        [Column("lick_timestamp")]
        public DateTime? LickTimestamp { get; set; }

        /// <summary>LICK variant used: standard, uv, omniView, omegaCelestial, sovereign, etc.</summary>
        [Column("lick_variant")]
        [MaxLength(50)]
        public string? LickVariant { get; set; }

        /// <summary>LICK signer ID</summary>
        [Column("lick_signer_id")]
        [MaxLength(100)]
        public string? LickSignerId { get; set; }

        /// <summary>Spend-before-post enabled</summary>
        [Column("spend_before_post")]
        public bool SpendBeforePost { get; set; } = false;

        /// <summary>Lawyer trust routing enabled</summary>
        [Column("lawyer_trust_routing")]
        public bool LawyerTrustRouting { get; set; } = false;

        /// <summary>Vault-to-vault liquidity shift</summary>
        [Column("vault_liquidity_shift")]
        public bool VaultLiquidityShift { get; set; } = false;

        /// <summary>Policy gate that authorized this override</summary>
        [Column("policy_gate")]
        [MaxLength(100)]
        public string? PolicyGate { get; set; }

        /// <summary>Policy gate approval reference</summary>
        [Column("policy_approval_reference")]
        [MaxLength(100)]
        public string? PolicyApprovalReference { get; set; }

        /// <summary>Authorized signers (JSON array)</summary>
        [Column("authorized_signers", TypeName = "nvarchar(max)")]
        public string? AuthorizedSignersJson { get; set; }

        /// <summary>Multi-sig threshold required</summary>
        [Column("multisig_threshold")]
        public int MultisigThreshold { get; set; } = 1;

        /// <summary>Multi-sig signatures collected</summary>
        [Column("multisig_collected")]
        public int MultisigCollected { get; set; } = 0;

        /// <summary>Bank posting status: PENDING, POSTED, RECONCILED, MISMATCH</summary>
        [Column("bank_posting_status")]
        [MaxLength(30)]
        public string BankPostingStatus { get; set; } = "PENDING";

        /// <summary>Bank posting timestamp</summary>
        [Column("bank_posting_at")]
        public DateTime? BankPostingAt { get; set; }

        /// <summary>Bank posting reference</summary>
        [Column("bank_posting_reference")]
        [MaxLength(100)]
        public string? BankPostingReference { get; set; }

        /// <summary>Reconciliation status: PENDING, IN_PROGRESS, RECONCILED, MISMATCH</summary>
        [Column("reconciliation_status")]
        [MaxLength(30)]
        public string ReconciliationStatus { get; set; } = "PENDING";

        /// <summary>Reconciliation mismatch amount (if any)</summary>
        [Column("reconciliation_mismatch_amount")]
        [Precision(38, 4)]
        public decimal? ReconciliationMismatchAmount { get; set; }

        /// <summary>Reconciliation notes</summary>
        [Column("reconciliation_notes")]
        [MaxLength(1000)]
        public string? ReconciliationNotes { get; set; }

        /// <summary>Evidence pack reference</summary>
        [Column("evidence_pack_reference")]
        [MaxLength(100)]
        public string? EvidencePackReference { get; set; }

        /// <summary>Audit trail hash</summary>
        [Column("audit_trail_hash")]
        [MaxLength(64)]
        public string? AuditTrailHash { get; set; }

        /// <summary>Blockchain anchor transaction hash</summary>
        [Column("blockchain_anchor_hash")]
        [MaxLength(100)]
        public string? BlockchainAnchorHash { get; set; }

        /// <summary>Blockchain anchor timestamp</summary>
        [Column("blockchain_anchor_at")]
        public DateTime? BlockchainAnchorAt { get; set; }

        /// <summary>Additional metadata (JSON)</summary>
        [Column("metadata_json", TypeName = "nvarchar(max)")]
        public string? MetadataJson { get; set; }

        /// <summary>Record creation timestamp</summary>
        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        /// <summary>User/system that created this record</summary>
        [Column("created_by")]
        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        /// <summary>Last update timestamp</summary>
        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        /// <summary>User/system that last updated this record</summary>
        [Column("updated_by")]
        [MaxLength(100)]
        public string? UpdatedBy { get; set; }

        /// <summary>Row version for optimistic concurrency</summary>
        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }

        /// <summary>Navigation property to LedgerTruthEvent</summary>
        [ForeignKey(nameof(LedgerTruthEventId))]
        public virtual LedgerTruthEventEntity? LedgerTruthEvent { get; set; }
    }

    /// <summary>
    /// Treasury assertion types
    /// </summary>
    public static class TreasuryAssertionTypes
    {
        public const string CREDIT_ASSERTION = "CREDIT_ASSERTION";
        public const string SPEND_AUTHORITY = "SPEND_AUTHORITY";
        public const string LIQUIDITY_ROUTING = "LIQUIDITY_ROUTING";
        public const string SETTLEMENT_CONTINUATION = "SETTLEMENT_CONTINUATION";
        public const string VAULT_SHIFT = "VAULT_SHIFT";
        public const string LAWYER_TRUST = "LAWYER_TRUST";

        public static readonly string[] AllTypes = new[]
        {
            CREDIT_ASSERTION, SPEND_AUTHORITY, LIQUIDITY_ROUTING,
            SETTLEMENT_CONTINUATION, VAULT_SHIFT, LAWYER_TRUST
        };
    }

    /// <summary>
    /// Treasury override assertion statuses
    /// </summary>
    public static class TreasuryOverrideStatus
    {
        public const string INITIATED = "INITIATED";
        public const string ASSERTED = "ASSERTED";
        public const string CONFIRMED = "CONFIRMED";
        public const string RELEASED = "RELEASED";
        public const string RECONCILED = "RECONCILED";
        public const string WITHDRAWN = "WITHDRAWN";
        public const string REJECTED = "REJECTED";

        public static readonly string[] AllStatuses = new[]
        {
            INITIATED, ASSERTED, CONFIRMED, RELEASED, RECONCILED, WITHDRAWN, REJECTED
        };
    }

    /// <summary>
    /// Bank posting statuses
    /// </summary>
    public static class BankPostingStatus
    {
        public const string PENDING = "PENDING";
        public const string POSTED = "POSTED";
        public const string RECONCILED = "RECONCILED";
        public const string MISMATCH = "MISMATCH";
        public const string SUPPRESSED = "SUPPRESSED";
    }
}
