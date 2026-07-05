using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.AssetLifecycle
{
    [Table("assets")]
    public class AssetEntity
    {
        [Key]
        [MaxLength(64)]
        [Column("asset_id")]
        public string AssetId { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        [Column("asset_name")]
        public string AssetName { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        [Column("symbol")]
        public string Symbol { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("asset_type")]
        public string AssetType { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("asset_class")]
        public string AssetClass { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("issuer_entity_id")]
        public string IssuerEntityId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("lifecycle_state")]
        public string LifecycleState { get; set; } = "DRAFT";

        [Column("jurisdictions", TypeName = "jsonb")]
        public string Jurisdictions { get; set; } = "[]";

        [Required]
        [MaxLength(64)]
        [Column("custody_model")]
        public string CustodyModel { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("issuance_model")]
        public string IssuanceModel { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("redemption_model")]
        public string RedemptionModel { get; set; } = string.Empty;

        [Column("supply_policy", TypeName = "jsonb")]
        public string SupplyPolicy { get; set; } = "{}";

        [Column("transfer_rules", TypeName = "jsonb")]
        public string TransferRules { get; set; } = "{}";

        [Column("risk_declaration", TypeName = "jsonb")]
        public string RiskDeclaration { get; set; } = "{}";

        [Column("legal_documentation", TypeName = "jsonb")]
        public string LegalDocumentation { get; set; } = "{}";

        [Column("reserve_proof", TypeName = "jsonb")]
        public string ReserveProof { get; set; } = "{}";

        [Column("compliance_disclosures", TypeName = "jsonb")]
        public string ComplianceDisclosures { get; set; } = "{}";

        [Column("requested_capabilities", TypeName = "jsonb")]
        public string RequestedCapabilities { get; set; } = "[]";

        [Column("target_platforms", TypeName = "jsonb")]
        public string TargetPlatforms { get; set; } = "[]";

        [Column("total_supply", TypeName = "decimal(38,18)")]
        public decimal TotalSupply { get; set; }

        [Column("circulating_supply", TypeName = "decimal(38,18)")]
        public decimal CirculatingSupply { get; set; }

        [Column("frozen_supply", TypeName = "decimal(38,18)")]
        public decimal FrozenSupply { get; set; }

        [MaxLength(16)]
        [Column("denomination_currency")]
        public string DenominationCurrency { get; set; } = "USD";

        [Column("is_transferable")]
        public bool IsTransferable { get; set; } = true;

        [Column("is_mintable")]
        public bool IsMintable { get; set; } = true;

        [Column("is_burnable")]
        public bool IsBurnable { get; set; } = true;

        [Column("is_freezable")]
        public bool IsFreezable { get; set; } = true;

        [MaxLength(64)]
        [Column("capability_contract_id")]
        public string CapabilityContractId { get; set; } = string.Empty;

        [MaxLength(64)]
        [Column("liquidity_profile_id")]
        public string LiquidityProfileId { get; set; } = string.Empty;

        [Column("current_risk_score", TypeName = "decimal(5,2)")]
        public decimal CurrentRiskScore { get; set; }

        [MaxLength(32)]
        [Column("current_risk_tier")]
        public string CurrentRiskTier { get; set; } = string.Empty;

        [Column("metadata", TypeName = "jsonb")]
        public string Metadata { get; set; } = "{}";

        [MaxLength(64)]
        [Column("created_by")]
        public string CreatedBy { get; set; } = string.Empty;

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [Column("activated_at")]
        public DateTime? ActivatedAt { get; set; }

        [Column("dissolved_at")]
        public DateTime? DissolvedAt { get; set; }

        [MaxLength(64)]
        [Column("audit_hash")]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("asset_applications")]
    public class AssetApplicationEntity
    {
        [Key]
        [MaxLength(64)]
        [Column("application_id")]
        public string ApplicationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("asset_id")]
        public string AssetId { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        [Column("asset_name")]
        public string AssetName { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        [Column("symbol")]
        public string Symbol { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("asset_type")]
        public string AssetType { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("asset_class")]
        public string AssetClass { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("issuer_entity_id")]
        public string IssuerEntityId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("application_state")]
        public string ApplicationState { get; set; } = "SUBMITTED";

        [Column("jurisdictions", TypeName = "jsonb")]
        public string Jurisdictions { get; set; } = "[]";

        [MaxLength(64)]
        [Column("custody_model")]
        public string CustodyModel { get; set; } = string.Empty;

        [MaxLength(64)]
        [Column("issuance_model")]
        public string IssuanceModel { get; set; } = string.Empty;

        [MaxLength(64)]
        [Column("redemption_model")]
        public string RedemptionModel { get; set; } = string.Empty;

        [Column("supply_policy", TypeName = "jsonb")]
        public string SupplyPolicy { get; set; } = "{}";

        [Column("transfer_rules", TypeName = "jsonb")]
        public string TransferRules { get; set; } = "{}";

        [Column("risk_declaration", TypeName = "jsonb")]
        public string RiskDeclaration { get; set; } = "{}";

        [Column("legal_documentation", TypeName = "jsonb")]
        public string LegalDocumentation { get; set; } = "{}";

        [Column("reserve_proof", TypeName = "jsonb")]
        public string ReserveProof { get; set; } = "{}";

        [Column("compliance_disclosures", TypeName = "jsonb")]
        public string ComplianceDisclosures { get; set; } = "{}";

        [Column("requested_capabilities", TypeName = "jsonb")]
        public string RequestedCapabilities { get; set; } = "[]";

        [Column("target_platforms", TypeName = "jsonb")]
        public string TargetPlatforms { get; set; } = "[]";

        [Column("submission_data", TypeName = "jsonb")]
        public string SubmissionData { get; set; } = "{}";

        [Column("validation_results", TypeName = "jsonb")]
        public string ValidationResults { get; set; } = "{}";

        [Column("validation_result", TypeName = "jsonb")]
        public string ValidationResult { get; set; } = "{}";

        [Column("review_notes", TypeName = "jsonb")]
        public string ReviewNotes { get; set; } = "[]";

        [Column("rejection_reasons", TypeName = "jsonb")]
        public string RejectionReasons { get; set; } = "[]";

        [MaxLength(256)]
        [Column("reviewed_by")]
        public string ReviewedBy { get; set; } = string.Empty;

        [MaxLength(64)]
        [Column("submitted_by")]
        public string SubmittedBy { get; set; } = string.Empty;

        [Column("submitted_at")]
        public DateTime SubmittedAt { get; set; } = DateTime.UtcNow;

        [Column("validated_at")]
        public DateTime? ValidatedAt { get; set; }

        [Column("reviewed_at")]
        public DateTime? ReviewedAt { get; set; }

        [Column("approved_at")]
        public DateTime? ApprovedAt { get; set; }

        [Column("rejected_at")]
        public DateTime? RejectedAt { get; set; }

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        [Column("audit_hash")]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("asset_capability_contracts")]
    public class AssetCapabilityContractEntity
    {
        [Key]
        [MaxLength(64)]
        [Column("contract_id")]
        public string ContractId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("asset_id")]
        public string AssetId { get; set; } = string.Empty;

        [Column("settlement_rails", TypeName = "jsonb")]
        public string SettlementRails { get; set; } = "[]";

        [Column("ledger_requirements", TypeName = "jsonb")]
        public string LedgerRequirements { get; set; } = "{}";

        [Column("reporting_obligations", TypeName = "jsonb")]
        public string ReportingObligations { get; set; } = "[]";

        [Column("compliance_controls", TypeName = "jsonb")]
        public string ComplianceControls { get; set; } = "[]";

        [Column("monitoring_controls", TypeName = "jsonb")]
        public string MonitoringControls { get; set; } = "[]";

        [Column("liquidity_features", TypeName = "jsonb")]
        public string LiquidityFeatures { get; set; } = "[]";

        [Column("monetisation_permissions", TypeName = "jsonb")]
        public string MonetisationPermissions { get; set; } = "[]";

        [Column("transfer_permissions", TypeName = "jsonb")]
        public string TransferPermissions { get; set; } = "[]";

        [Column("upgrade_roadmap", TypeName = "jsonb")]
        public string UpgradeRoadmap { get; set; } = "{}";

        [Column("risk_report", TypeName = "jsonb")]
        public string RiskReport { get; set; } = "{}";

        [Column("contract_signature")]
        public string ContractSignature { get; set; } = string.Empty;

        [MaxLength(64)]
        [Column("signed_by")]
        public string SignedBy { get; set; } = string.Empty;

        [Column("signed_at")]
        public DateTime? SignedAt { get; set; }

        [Column("is_active")]
        public bool IsActive { get; set; } = true;

        [MaxLength(32)]
        [Column("contract_state")]
        public string ContractState { get; set; } = "DRAFT";

        [Column("contract_version")]
        public int ContractVersion { get; set; } = 1;

        [Column("version")]
        public int Version { get; set; } = 1;

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        [Column("audit_hash")]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("asset_liquidity_profiles")]
    public class AssetLiquidityProfileEntity
    {
        [Key]
        [MaxLength(64)]
        [Column("profile_id")]
        public string ProfileId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("asset_id")]
        public string AssetId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("liquidity_state")]
        public string LiquidityState { get; set; } = "PRE_LIQUID";

        [Column("liquidity_sources", TypeName = "jsonb")]
        public string LiquiditySources { get; set; } = "[]";

        [Column("active_sources", TypeName = "jsonb")]
        public string ActiveSources { get; set; } = "[]";

        [Column("total_liquidity", TypeName = "decimal(38,18)")]
        public decimal TotalLiquidity { get; set; }

        [Column("available_liquidity", TypeName = "decimal(38,18)")]
        public decimal AvailableLiquidity { get; set; }

        [Column("reserved_liquidity", TypeName = "decimal(38,18)")]
        public decimal ReservedLiquidity { get; set; }

        [Column("frozen_liquidity", TypeName = "decimal(38,18)")]
        public decimal FrozenLiquidity { get; set; }

        [Column("throttled_liquidity", TypeName = "decimal(38,18)")]
        public decimal ThrottledLiquidity { get; set; }

        [Column("minimum_liquidity_threshold", TypeName = "decimal(38,18)")]
        public decimal MinimumLiquidityThreshold { get; set; }

        [Column("maximum_liquidity_cap", TypeName = "decimal(38,18)")]
        public decimal MaximumLiquidityCap { get; set; }

        [Column("throttle_policy", TypeName = "jsonb")]
        public string ThrottlePolicy { get; set; } = "{}";

        [Column("throttle_config", TypeName = "jsonb")]
        public string ThrottleConfig { get; set; } = "{}";

        [Column("rebalance_policy", TypeName = "jsonb")]
        public string RebalancePolicy { get; set; } = "{}";

        [Column("rebalance_config", TypeName = "jsonb")]
        public string RebalanceConfig { get; set; } = "{}";

        [Column("pool_allocations", TypeName = "jsonb")]
        public string PoolAllocations { get; set; } = "{}";

        [Column("is_throttled")]
        public bool IsThrottled { get; set; }

        [Column("is_frozen")]
        public bool IsFrozen { get; set; }

        [Column("last_rebalance_at")]
        public DateTime? LastRebalanceAt { get; set; }

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        [Column("audit_hash")]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("asset_liquidity_events")]
    public class AssetLiquidityEventEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        [Column("event_id")]
        public long EventId { get; set; }

        [Required]
        [MaxLength(64)]
        [Column("asset_id")]
        public string AssetId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("profile_id")]
        public string ProfileId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("operation")]
        public string Operation { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("source_type")]
        public string SourceType { get; set; } = string.Empty;

        [Column("amount", TypeName = "decimal(38,18)")]
        public decimal Amount { get; set; }

        [MaxLength(16)]
        [Column("currency")]
        public string Currency { get; set; } = "USD";

        [Column("previous_balance", TypeName = "decimal(38,18)")]
        public decimal PreviousBalance { get; set; }

        [Column("new_balance", TypeName = "decimal(38,18)")]
        public decimal NewBalance { get; set; }

        [Column("operation_data", TypeName = "jsonb")]
        public string OperationData { get; set; } = "{}";

        [Column("policy_check", TypeName = "jsonb")]
        public string PolicyCheck { get; set; } = "{}";

        [MaxLength(64)]
        [Column("initiated_by")]
        public string InitiatedBy { get; set; } = string.Empty;

        [Column("approvals", TypeName = "jsonb")]
        public string Approvals { get; set; } = "[]";

        [MaxLength(64)]
        [Column("policy_check_result")]
        public string PolicyCheckResult { get; set; } = "pending";

        [Column("signature")]
        public string Signature { get; set; } = string.Empty;

        [Column("signature_hash")]
        public string SignatureHash { get; set; } = string.Empty;

        [Column("is_reversible")]
        public bool IsReversible { get; set; } = true;

        [Column("reversed_at")]
        public DateTime? ReversedAt { get; set; }

        [MaxLength(64)]
        [Column("reversal_reason")]
        public string ReversalReason { get; set; } = string.Empty;

        [Column("occurred_at")]
        public DateTime OccurredAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        [Column("audit_hash")]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("asset_dissolution_records")]
    public class AssetDissolutionRecordEntity
    {
        [Key]
        [MaxLength(64)]
        [Column("dissolution_id")]
        public string DissolutionId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("asset_id")]
        public string AssetId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("dissolution_mode")]
        public string DissolutionMode { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("dissolution_state")]
        public string DissolutionState { get; set; } = "INITIATED";

        [Column("threshold_signatures", TypeName = "jsonb")]
        public string ThresholdSignatures { get; set; } = "[]";

        [Column("ledger_entry_hash")]
        public string LedgerEntryHash { get; set; } = string.Empty;

        [Column("supply_at_dissolution", TypeName = "decimal(38,18)")]
        public decimal SupplyAtDissolution { get; set; }

        [Column("circulating_at_dissolution", TypeName = "decimal(38,18)")]
        public decimal CirculatingAtDissolution { get; set; }

        [Column("frozen_at_dissolution", TypeName = "decimal(38,18)")]
        public decimal FrozenAtDissolution { get; set; }

        [Column("supply_reconciliation", TypeName = "jsonb")]
        public string SupplyReconciliation { get; set; } = "{}";

        [Column("reconciliation_report", TypeName = "jsonb")]
        public string ReconciliationReport { get; set; } = "{}";

        [MaxLength(64)]
        [Column("target_asset_id")]
        public string TargetAssetId { get; set; } = string.Empty;

        [MaxLength(64)]
        [Column("replacement_asset_id")]
        public string ReplacementAssetId { get; set; } = string.Empty;

        [Column("balance_migration", TypeName = "jsonb")]
        public string BalanceMigration { get; set; } = "{}";

        [Column("lick_operations_required")]
        public int LickOperationsRequired { get; set; } = 16;

        [Column("lick_operations_completed")]
        public int LickOperationsCompleted { get; set; }

        [Column("lick_operation_log", TypeName = "jsonb")]
        public string LickOperationLog { get; set; } = "[]";

        [Column("scheduled_at")]
        public DateTime? ScheduledAt { get; set; }

        [Column("expiry_date")]
        public DateTime? ExpiryDate { get; set; }

        [Column("execution_log", TypeName = "jsonb")]
        public string ExecutionLog { get; set; } = "[]";

        [MaxLength(64)]
        [Column("initiated_by")]
        public string InitiatedBy { get; set; } = string.Empty;

        [Column("approvals", TypeName = "jsonb")]
        public string Approvals { get; set; } = "[]";

        [Column("started_at")]
        public DateTime StartedAt { get; set; } = DateTime.UtcNow;

        [Column("initiated_at")]
        public DateTime InitiatedAt { get; set; } = DateTime.UtcNow;

        [Column("completed_at")]
        public DateTime? CompletedAt { get; set; }

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        [Column("audit_hash")]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("asset_integrations")]
    public class AssetIntegrationEntity
    {
        [Key]
        [MaxLength(64)]
        [Column("integration_id")]
        public string IntegrationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("asset_id")]
        public string AssetId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        [Column("integration_type")]
        public string IntegrationType { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        [Column("target_system")]
        public string TargetSystem { get; set; } = string.Empty;

        [MaxLength(64)]
        [Column("integration_state")]
        public string IntegrationState { get; set; } = "PENDING";

        [MaxLength(64)]
        [Column("status")]
        public string Status { get; set; } = "pending";

        [Column("endpoint")]
        public string Endpoint { get; set; } = string.Empty;

        [Column("configuration", TypeName = "jsonb")]
        public string Configuration { get; set; } = "{}";

        [Column("config", TypeName = "jsonb")]
        public string Config { get; set; } = "{}";

        [Column("health_check_url")]
        public string HealthCheckUrl { get; set; } = string.Empty;

        [Column("supports_replay")]
        public bool SupportsReplay { get; set; } = true;

        [Column("supports_idempotency")]
        public bool SupportsIdempotency { get; set; } = true;

        [Column("supports_tracing")]
        public bool SupportsTracing { get; set; } = true;

        [Column("supports_failover")]
        public bool SupportsFailover { get; set; } = true;

        [Column("last_sync_at")]
        public DateTime? LastSyncAt { get; set; }

        [Column("last_verified_at")]
        public DateTime? LastVerifiedAt { get; set; }

        [Column("provisioned_at")]
        public DateTime ProvisionedAt { get; set; } = DateTime.UtcNow;

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        [Column("audit_hash")]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("asset_reporting_subscriptions")]
    public class AssetReportingSubscriptionEntity
    {
        [Key]
        [MaxLength(64)]
        [Column("subscription_id")]
        public string SubscriptionId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("asset_id")]
        public string AssetId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("subscription_type")]
        public string SubscriptionType { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        [Column("report_type")]
        public string ReportType { get; set; } = string.Empty;

        [Column("schedule")]
        public string Schedule { get; set; } = string.Empty;

        [Column("webhook_url")]
        public string WebhookUrl { get; set; } = string.Empty;

        [Column("configuration", TypeName = "jsonb")]
        public string Configuration { get; set; } = "{}";

        [Column("is_active")]
        public bool IsActive { get; set; } = true;

        [MaxLength(64)]
        [Column("subscribed_by")]
        public string SubscribedBy { get; set; } = string.Empty;

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        [Column("audit_hash")]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("asset_risk_scores")]
    public class AssetRiskScoreEntity
    {
        [Key]
        [MaxLength(64)]
        [Column("score_id")]
        public string ScoreId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("asset_id")]
        public string AssetId { get; set; } = string.Empty;

        [Column("overall_score", TypeName = "decimal(5,2)")]
        public decimal OverallScore { get; set; }

        [Required]
        [MaxLength(32)]
        [Column("risk_tier")]
        public string RiskTier { get; set; } = "Moderate";

        [Column("volatility_score", TypeName = "decimal(5,2)")]
        public decimal VolatilityScore { get; set; }

        [Column("liquidity_depth_score", TypeName = "decimal(5,2)")]
        public decimal LiquidityDepthScore { get; set; }

        [Column("settlement_reliability_score", TypeName = "decimal(5,2)")]
        public decimal SettlementReliabilityScore { get; set; }

        [Column("redemption_pressure_score", TypeName = "decimal(5,2)")]
        public decimal RedemptionPressureScore { get; set; }

        [Column("anomaly_signal_score", TypeName = "decimal(5,2)")]
        public decimal AnomalySignalScore { get; set; }

        [Column("jurisdiction_risk_score", TypeName = "decimal(5,2)")]
        public decimal JurisdictionRiskScore { get; set; }

        [Column("compliance_flag_score", TypeName = "decimal(5,2)")]
        public decimal ComplianceFlagScore { get; set; }

        [Column("issuer_health_score", TypeName = "decimal(5,2)")]
        public decimal IssuerHealthScore { get; set; }

        [Column("scoring_inputs", TypeName = "jsonb")]
        public string ScoringInputs { get; set; } = "{}";

        [Column("factor_weights", TypeName = "jsonb")]
        public string FactorWeights { get; set; } = "{}";

        [Column("triggered_controls", TypeName = "jsonb")]
        public string TriggeredControls { get; set; } = "[]";

        [Column("triggered_action")]
        public string TriggeredAction { get; set; } = string.Empty;

        [Column("score_change", TypeName = "decimal(5,2)")]
        public decimal ScoreChange { get; set; }

        [MaxLength(64)]
        [Column("previous_tier")]
        public string PreviousTier { get; set; } = string.Empty;

        [Column("previous_score", TypeName = "decimal(5,2)")]
        public decimal PreviousScore { get; set; }

        [MaxLength(256)]
        [Column("evaluated_by")]
        public string EvaluatedBy { get; set; } = string.Empty;

        [Column("evidence_hash")]
        public string EvidenceHash { get; set; } = string.Empty;

        [Column("evaluated_at")]
        public DateTime EvaluatedAt { get; set; } = DateTime.UtcNow;

        [Column("computed_at")]
        public DateTime ComputedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        [Column("audit_hash")]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("asset_audit_log")]
    public class AssetAuditLogEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        [Column("id")]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        [Column("asset_id")]
        public string AssetId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        [Column("action")]
        public string Action { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        [Column("actor")]
        public string Actor { get; set; } = string.Empty;

        [MaxLength(64)]
        [Column("actor_role")]
        public string ActorRole { get; set; } = string.Empty;

        [MaxLength(64)]
        [Column("from_state")]
        public string FromState { get; set; } = string.Empty;

        [MaxLength(64)]
        [Column("to_state")]
        public string ToState { get; set; } = string.Empty;

        [Column("detail", TypeName = "jsonb")]
        public string Detail { get; set; } = "{}";

        [Column("policy_evaluation", TypeName = "jsonb")]
        public string PolicyEvaluation { get; set; } = "{}";

        [MaxLength(64)]
        [Column("ip_address")]
        public string IpAddress { get; set; } = string.Empty;

        [MaxLength(128)]
        [Column("correlation_id")]
        public string CorrelationId { get; set; } = string.Empty;

        [Column("evidence_hash")]
        public string EvidenceHash { get; set; } = string.Empty;

        [Column("is_immutable")]
        public bool IsImmutable { get; set; } = true;

        [Column("retention_expires_at")]
        public DateTime RetentionExpiresAt { get; set; } = DateTime.UtcNow.AddDays(2555);

        [Column("occurred_at")]
        public DateTime OccurredAt { get; set; } = DateTime.UtcNow;
    }

    [Table("asset_tokenisation_records")]
    public class AssetTokenisationRecordEntity
    {
        [Key]
        [MaxLength(64)]
        [Column("tokenisation_id")]
        public string TokenisationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("asset_id")]
        public string AssetId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("source_asset_type")]
        public string SourceAssetType { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("tokenisation_type")]
        public string TokenisationType { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("tokenisation_state")]
        public string TokenisationState { get; set; } = "PENDING";

        [Column("amount", TypeName = "decimal(38,18)")]
        public decimal Amount { get; set; }

        [Column("legal_authority", TypeName = "jsonb")]
        public string LegalAuthority { get; set; } = "{}";

        [Column("legal_authority_proof", TypeName = "jsonb")]
        public string LegalAuthorityProof { get; set; } = "{}";

        [Column("custody_proof", TypeName = "jsonb")]
        public string CustodyProof { get; set; } = "{}";

        [Column("reserve_proof", TypeName = "jsonb")]
        public string ReserveProof { get; set; } = "{}";

        [Column("issuance_rules", TypeName = "jsonb")]
        public string IssuanceRules { get; set; } = "{}";

        [Column("redemption_rules", TypeName = "jsonb")]
        public string RedemptionRules { get; set; } = "{}";

        [Column("underlying_asset_ref")]
        public string UnderlyingAssetRef { get; set; } = string.Empty;

        [Column("token_contract_address")]
        public string TokenContractAddress { get; set; } = string.Empty;

        [Column("mint_transaction_hash")]
        public string MintTransactionHash { get; set; } = string.Empty;

        [Column("tokenised_amount", TypeName = "decimal(38,18)")]
        public decimal TokenisedAmount { get; set; }

        [Column("validation_results", TypeName = "jsonb")]
        public string ValidationResults { get; set; } = "{}";

        [MaxLength(256)]
        [Column("actor")]
        public string Actor { get; set; } = string.Empty;

        [MaxLength(64)]
        [Column("initiated_by")]
        public string InitiatedBy { get; set; } = string.Empty;

        [Column("approvals", TypeName = "jsonb")]
        public string Approvals { get; set; } = "[]";

        [Column("evidence_hash")]
        public string EvidenceHash { get; set; } = string.Empty;

        [Column("tokenised_at")]
        public DateTime TokenisedAt { get; set; } = DateTime.UtcNow;

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [Column("completed_at")]
        public DateTime? CompletedAt { get; set; }

        [MaxLength(64)]
        [Column("audit_hash")]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("asset_monetisation_records")]
    public class AssetMonetisationRecordEntity
    {
        [Key]
        [MaxLength(64)]
        [Column("monetisation_id")]
        public string MonetisationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("asset_id")]
        public string AssetId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("monetisation_type")]
        public string MonetisationType { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("monetisation_state")]
        public string MonetisationState { get; set; } = "PENDING";

        [MaxLength(64)]
        [Column("counterparty_id")]
        public string CounterpartyId { get; set; } = string.Empty;

        [Column("principal_amount", TypeName = "decimal(38,18)")]
        public decimal PrincipalAmount { get; set; }

        [Column("yield_rate", TypeName = "decimal(10,6)")]
        public decimal YieldRate { get; set; }

        [Column("accrued_yield", TypeName = "decimal(38,18)")]
        public decimal AccruedYield { get; set; }

        [Column("duration_days")]
        public int DurationDays { get; set; }

        [Column("terms", TypeName = "jsonb")]
        public string Terms { get; set; } = "{}";

        [Column("policy_approval", TypeName = "jsonb")]
        public string PolicyApproval { get; set; } = "{}";

        [Column("risk_score_at_creation", TypeName = "decimal(5,2)")]
        public decimal RiskScoreAtCreation { get; set; }

        [Column("monitoring_config", TypeName = "jsonb")]
        public string MonitoringConfig { get; set; } = "{}";

        [Column("is_revocable")]
        public bool IsRevocable { get; set; } = true;

        [Column("revoked_at")]
        public DateTime? RevokedAt { get; set; }

        [MaxLength(256)]
        [Column("revocation_reason")]
        public string RevocationReason { get; set; } = string.Empty;

        [MaxLength(64)]
        [Column("initiated_by")]
        public string InitiatedBy { get; set; } = string.Empty;

        [Column("approvals", TypeName = "jsonb")]
        public string Approvals { get; set; } = "[]";

        [Column("expires_at")]
        public DateTime? ExpiresAt { get; set; }

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("maturity_date")]
        public DateTime? MaturityDate { get; set; }

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        [Column("audit_hash")]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("asset_monitoring_events")]
    public class AssetMonitoringEventEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        [Column("event_id")]
        public long EventId { get; set; }

        [Required]
        [MaxLength(64)]
        [Column("asset_id")]
        public string AssetId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        [Column("event_type")]
        public string EventType { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        [Column("severity")]
        public string Severity { get; set; } = "info";

        [Column("description")]
        public string Description { get; set; } = string.Empty;

        [Column("event_data", TypeName = "jsonb")]
        public string EventData { get; set; } = "{}";

        [Column("metric_values", TypeName = "jsonb")]
        public string MetricValues { get; set; } = "{}";

        [Column("threshold_breached", TypeName = "jsonb")]
        public string ThresholdBreached { get; set; } = "{}";

        [Column("thresholds_breached", TypeName = "jsonb")]
        public string ThresholdsBreached { get; set; } = "[]";

        [Column("auto_action_taken")]
        public string AutoActionTaken { get; set; } = string.Empty;

        [Column("auto_action_executed")]
        public bool AutoActionExecuted { get; set; }

        [Column("auto_actions_taken", TypeName = "jsonb")]
        public string AutoActionsTaken { get; set; } = "[]";

        [MaxLength(32)]
        [Column("escalation_level")]
        public string EscalationLevel { get; set; } = string.Empty;

        [Column("requires_escalation")]
        public bool RequiresEscalation { get; set; }

        [MaxLength(64)]
        [Column("escalated_to")]
        public string EscalatedTo { get; set; } = string.Empty;

        [MaxLength(128)]
        [Column("correlation_id")]
        public string CorrelationId { get; set; } = string.Empty;

        [Column("resolved")]
        public bool Resolved { get; set; }

        [Column("resolved_at")]
        public DateTime? ResolvedAt { get; set; }

        [MaxLength(256)]
        [Column("resolution_detail")]
        public string ResolutionDetail { get; set; } = string.Empty;

        [Column("detected_at")]
        public DateTime DetectedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        [Column("audit_hash")]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("asset_network_tokens")]
    public class AssetNetworkTokenEntity
    {
        [Key]
        [MaxLength(64)]
        [Column("network_token_id")]
        public string NetworkTokenId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("asset_id")]
        public string AssetId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("token_type")]
        public string TokenType { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        [Column("token_state")]
        public string TokenState { get; set; } = "INACTIVE";

        [Required]
        [MaxLength(128)]
        [Column("token_reference")]
        public string TokenReference { get; set; } = string.Empty;

        [MaxLength(64)]
        [Column("token_requestor_id")]
        public string TokenRequestorId { get; set; } = string.Empty;

        [MaxLength(128)]
        [Column("token_requestor_name")]
        public string TokenRequestorName { get; set; } = string.Empty;

        [Column("domain_restrictions", TypeName = "jsonb")]
        public string DomainRestrictions { get; set; } = "[]";

        [MaxLength(64)]
        [Column("network")]
        public string Network { get; set; } = string.Empty;

        [MaxLength(64)]
        [Column("network_token_suffix")]
        public string NetworkTokenSuffix { get; set; } = string.Empty;

        [Column("cryptogram_config", TypeName = "jsonb")]
        public string CryptogramConfig { get; set; } = "{}";

        [MaxLength(128)]
        [Column("provisioned_by")]
        public string ProvisionedBy { get; set; } = string.Empty;

        [MaxLength(64)]
        [Column("correlation_id")]
        public string CorrelationId { get; set; } = string.Empty;

        [Column("evidence_hash")]
        public string EvidenceHash { get; set; } = string.Empty;

        [Column("last_cryptogram_at")]
        public DateTime? LastCryptogramAt { get; set; }

        [Column("cryptogram_count")]
        public int CryptogramCount { get; set; }

        [Column("suspended_at")]
        public DateTime? SuspendedAt { get; set; }

        [MaxLength(256)]
        [Column("suspension_reason")]
        public string SuspensionReason { get; set; } = string.Empty;

        [Column("resumed_at")]
        public DateTime? ResumedAt { get; set; }

        [Column("deleted_at")]
        public DateTime? DeletedAt { get; set; }

        [MaxLength(256)]
        [Column("deletion_reason")]
        public string DeletionReason { get; set; } = string.Empty;

        [Column("expires_at")]
        public DateTime? ExpiresAt { get; set; }

        [Column("provisioned_at")]
        public DateTime ProvisionedAt { get; set; } = DateTime.UtcNow;

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        [Column("audit_hash")]
        public string AuditHash { get; set; } = string.Empty;

        [MaxLength(32)]
        [Column("token_tier")]
        public string TokenTier { get; set; } = "STANDARD";

        [MaxLength(64)]
        [Column("sovereign_entity_id")]
        public string SovereignEntityId { get; set; } = string.Empty;

        [MaxLength(64)]
        [Column("sovereign_jurisdiction")]
        public string SovereignJurisdiction { get; set; } = string.Empty;

        [MaxLength(64)]
        [Column("parent_token_id")]
        public string ParentTokenId { get; set; } = string.Empty;

        [MaxLength(64)]
        [Column("failover_network")]
        public string FailoverNetwork { get; set; } = string.Empty;

        [Column("geographic_restrictions", TypeName = "jsonb")]
        public string GeographicRestrictions { get; set; } = "[]";

        [Column("delegation_config", TypeName = "jsonb")]
        public string DelegationConfig { get; set; } = "{}";

        [Column("metadata", TypeName = "jsonb")]
        public string Metadata { get; set; } = "{}";

        [Column("lifecycle_events", TypeName = "jsonb")]
        public string LifecycleEvents { get; set; } = "[]";

        [Column("compliance_gates", TypeName = "jsonb")]
        public string ComplianceGates { get; set; } = "{}";

        [Column("risk_score")]
        public decimal RiskScore { get; set; }

        [MaxLength(32)]
        [Column("risk_tier")]
        public string RiskTier { get; set; } = "LOW";

        [Column("health_score")]
        public decimal HealthScore { get; set; } = 100;

        [Column("cryptogram_rate_limit")]
        public int CryptogramRateLimit { get; set; } = 1000;

        [Column("cryptogram_rate_window_minutes")]
        public int CryptogramRateWindowMinutes { get; set; } = 60;

        [Column("version")]
        public int Version { get; set; } = 1;

        [Column("renewed_at")]
        public DateTime? RenewedAt { get; set; }

        [Column("renewal_count")]
        public int RenewalCount { get; set; }

        [Column("emergency_frozen")]
        public bool EmergencyFrozen { get; set; }

        [Column("emergency_frozen_at")]
        public DateTime? EmergencyFrozenAt { get; set; }

        [MaxLength(256)]
        [Column("emergency_frozen_reason")]
        public string EmergencyFrozenReason { get; set; } = string.Empty;

        [MaxLength(128)]
        [Column("lick_signature")]
        public string LickSignature { get; set; } = string.Empty;

        [Column("multi_sig_required")]
        public bool MultiSigRequired { get; set; }

        [Column("multi_sig_config", TypeName = "jsonb")]
        public string MultiSigConfig { get; set; } = "{}";

        [Column("multi_sig_approvals", TypeName = "jsonb")]
        public string MultiSigApprovals { get; set; } = "[]";

        [Column("analytics", TypeName = "jsonb")]
        public string Analytics { get; set; } = "{}";

        [Column("migration_history", TypeName = "jsonb")]
        public string MigrationHistory { get; set; } = "[]";
    }
}
