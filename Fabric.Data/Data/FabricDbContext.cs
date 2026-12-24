using Fabric.Data.Entities;
using Fabric.Data.Entities.Ops;
using Fabric.Data.Entities.PostSettlement;
using Fabric.Data.Entities.Dashboard;
using Fabric.Data.Entities.CardIssuance;
using Fabric.Data.Entities.SettlementAuthority;
using Fabric.Data.Entities.Teams;
using Fabric.Data.Entities.BankOnboarding;
using Fabric.Data.Entities.PartnerIntegration;
using Fabric.Data.Entities.EntityIntegration;
using Fabric.Data.Entities.CorePlatform;
using Fabric.Data.Entities.NationOnboarding;
using Fabric.Data.Entities.AssetLifecycle;
using Fabric.Data.Entities.UnifiedOnboarding;

using Fabric.Data.Entities.LedgerAssertion;
using Fabric.Data.Entities.Sentinel;
using RailSync.Module.Entities;

using System;
using System.Linq;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data.Models;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext : DbContext
    {
        // Direct FabricDbContext resolution must receive the generic options type:
        // EF Core validates options.ContextType against the concrete context when
        // multiple DbContext types are registered. Keep this public ctor for DI.
        public FabricDbContext(DbContextOptions<FabricDbContext> opts) : base(opts) { }

        // Backward-compat module shims (LedgerDbContext, SentinelDbContext,
        // PaymentFinalityDbContext, TeamsApprovalDbContext, ...) inherit this context
        // and receive DbContextOptions<TShim>, which is not convertible to
        // DbContextOptions<FabricDbContext>. Protected non-generic construction lets
        // those shims compile without exposing an ambiguous ctor to DI.
        protected FabricDbContext(DbContextOptions opts) : base(opts) { }
        public DbSet<VaultRecord> Vaults { get; set; }
        public DbSet<IdentityRecord> Identities { get; set; }
        public DbSet<ValueRecord> Values { get; set; }
        public DbSet<SequenceRecord> Sequences { get; set; }
        public DbSet<BankAccountPairing> BankAccountPairings { get; set; }
        public DbSet<KoreIdType> KoreIdTypes { get; set; }
        public DbSet<KoreTreasury> KoreTreasuries { get; set; }
        public DbSet<KoreNetwork> KoreNetworks { get; set; }
        public DbSet<KoreNetworkCurrent> KoreNetworkCurrents { get; set; }
        public DbSet<KoreCurrency> KoreCurrencies { get; set; }
        public DbSet<ULLSnapshotEntity> ULLSnapshots { get; set; }
        public DbSet<StagedTransactionEntity> StagedTransactions { get; set; }
        public DbSet<SettlementTransactionEntity> SettlementTransactions { get; set; }
        public DbSet<GlAccountMappingEntity> GlAccountMappings { get; set; }
        public DbSet<TransferHoldEntity> TransferHolds { get; set; }

        public DbSet<KoreSequence> KoreSequences { get; set; }
        public DbSet<KoreGuidRegistry> KoreGuidRegistry { get; set; }
        public DbSet<TreasuryPidCode> TreasuryPidCodes { get; set; }

        public DbSet<ProductionUserRecord> ProductionUsers { get; set; }
        public DbSet<UserMigrationHistoryRecord> UserMigrationHistory { get; set; }
        public DbSet<MigrationNotificationRecord> MigrationNotifications { get; set; }

        public DbSet<TreasuryRecipient> TreasuryRecipients { get; set; }
        public DbSet<TreasuryReservation> TreasuryReservations { get; set; }
        public DbSet<VaultBalance> VaultBalances { get; set; }
        public DbSet<TreasuryTransfer> TreasuryTransfers { get; set; }
        public DbSet<BlackscreenAttestationRecord> BlackscreenAttestations { get; set; }

        public DbSet<CardRecord> CardRecords { get; set; }
        public DbSet<CardVaultPairing> CardVaultPairings { get; set; }
        public DbSet<CardTransaction> CardTransactions { get; set; }
        public DbSet<FundingSourceConfig> FundingSourceConfigs { get; set; }

        public DbSet<CISRecord> CISRecords { get; set; }
        public DbSet<CISOfficerRecord> CISOfficers { get; set; }
        public DbSet<CISDocumentRecord> CISDocuments { get; set; }
        public DbSet<CISBiometricRecord> CISBiometrics { get; set; }
        public DbSet<ULLComplianceBroadcastEntity> ULLComplianceBroadcasts { get; set; }
        public DbSet<UccFilingRecord> UccFilings { get; set; }

        public DbSet<NostroAccountEntity> NostroAccounts { get; set; }
        public DbSet<LinkedBankAccountEntity> LinkedBankAccounts { get; set; }
        public DbSet<NostroPaymentAuthorizationEntity> NostroPaymentAuthorizations { get; set; }
        public DbSet<NostroTransactionEntity> NostroTransactions { get; set; }
        public DbSet<VaultForcedCreditEntity> VaultForcedCredits { get; set; }

        public DbSet<CreditLineEntity> CreditLines { get; set; }
        public DbSet<CreditLineTransactionEntity> CreditLineTransactions { get; set; }

        public DbSet<AuditEventEntity> AuditEvents { get; set; }
        public DbSet<FabricLedgerEntryEntity> FabricLedgerEntries { get; set; }
        public DbSet<FabricLedgerTransactionEntity> FabricLedgerTransactions { get; set; }
        public DbSet<FabricLedgerAuditEntryEntity> FabricLedgerAuditEntries { get; set; }
        public DbSet<FabricLedgerReconciliationEntity> FabricLedgerReconciliations { get; set; }
        public DbSet<FabricInstitutionTopologyEntity> FabricInstitutionTopologies { get; set; }

        public DbSet<KoreIdAnchorEntity> KoreIdAnchors { get; set; }
        public DbSet<BeneficiaryEntity> Beneficiaries { get; set; }
        public DbSet<AuditLedgerReAnchorEntity> AuditLedgerReAnchors { get; set; }

        public DbSet<KRPTTriggerEntity> KRPTTriggers { get; set; }
        public DbSet<KRPTEventEntity> KRPTEvents { get; set; }
        public DbSet<KRPTQueueEntity> KRPTQueue { get; set; }
        public DbSet<KRPTArchiveEntity> KRPTArchive { get; set; }
        public DbSet<SentinelOperatorEntity> SentinelOperators { get; set; }
        public DbSet<AuditSentinelOperatorEntity> AuditSentinelOperators { get; set; }

        // Sentinel Live Monitor entities (per 06_Sentinel_Live_Monitor.txt blueprint)
        public DbSet<SentinelLiveMonitorStateEntity> SentinelLiveMonitorStates { get; set; }
        public DbSet<SentinelLiveMonitorAlertEntity> SentinelLiveMonitorAlerts { get; set; }
        public DbSet<SentinelLiveMonitorArtifactEntity> SentinelLiveMonitorArtifacts { get; set; }
        public DbSet<SentinelLiveMonitorRecoveryEntity> SentinelLiveMonitorRecoveries { get; set; }
        public DbSet<SentinelLiveMonitorDownstreamSystemEntity> SentinelLiveMonitorDownstreamSystems { get; set; }
        public DbSet<SentinelLiveMonitorAuthorityChainLinkEntity> SentinelLiveMonitorAuthorityChainLinks { get; set; }

        // Treasury Ops Contact Register entities
        public DbSet<TreasuryOpsContactEntity> TreasuryOpsContacts { get; set; }
        public DbSet<TreasuryOpsOutreachEntity> TreasuryOpsOutreachLogs { get; set; }

        // KoreCRM durable store (replaces in-process ConcurrentDictionary state)
        public DbSet<CrmContactEntity> CrmContacts { get; set; }
        public DbSet<CrmInteractionEntity> CrmInteractions { get; set; }
        public DbSet<CrmNoteEntity> CrmNotes { get; set; }
        public DbSet<CrmRelationshipEntity> CrmRelationships { get; set; }
        public DbSet<CrmBeneficiaryLinkEntity> CrmBeneficiaryLinks { get; set; }
        public DbSet<CrmDlqEntryEntity> CrmDlqEntries { get; set; }
        public DbSet<CrmApprovalEntity> CrmApprovals { get; set; }
        public DbSet<CrmAuditEntryEntity> CrmAuditEntries { get; set; }

        // Q.U.E.S.T. training attestation durable projection
        public DbSet<QuestTrainingAttestationEntity> QuestTrainingAttestations { get; set; }

        // KMA durable store (replaces process-local state in MoneyVisibilityService
        // and KMAAddressRegistryService)
        public DbSet<KmaAddressEntity> KmaAddresses { get; set; }
        public DbSet<KmaUserBalanceEntity> KmaUserBalances { get; set; }
        public DbSet<KmaLinkedAccountEntity> KmaLinkedAccounts { get; set; }
        public DbSet<KmaRecentActivityEntity> KmaRecentActivities { get; set; }
        public DbSet<KmaHoldingVaultEntity> KmaHoldingVaults { get; set; }
        public DbSet<KmaPullAggregateEntity> KmaPullAggregates { get; set; }

        // QGM identity registry (replaces process-local KoreIdFacetRegistry state)
        public DbSet<QgmKoreIdEntity> QgmKoreIds { get; set; }
        public DbSet<QgmKoreIdFacetEntity> QgmKoreIdFacets { get; set; }
        public DbSet<QgmKoreIdAliasEntity> QgmKoreIdAliases { get; set; }

        // Sovereign governance (replaces process-local engine state)
        public DbSet<SovereignArticleEntity> SovereignArticles { get; set; }
        public DbSet<SovereignAmendmentEntity> SovereignAmendments { get; set; }
        public DbSet<SovereignAmendmentVoteEntity> SovereignAmendmentVotes { get; set; }
        public DbSet<SovereignExemptionEntity> SovereignExemptions { get; set; }
        public DbSet<SovereignGuardrailEntity> SovereignGuardrails { get; set; }
        public DbSet<SovereignCanonBlockEntity> SovereignCanonBlocks { get; set; }
        public DbSet<SovereignAuditResultEntity> SovereignAuditResults { get; set; }

        // Territorial recognition/state (replaces process-local engine state)
        public DbSet<TerritorialPathwayEntity> TerritorialPathways { get; set; }
        public DbSet<TerritorialConflictRuleEntity> TerritorialConflictRules { get; set; }
        public DbSet<TerritorialTreatyTemplateEntity> TerritorialTreatyTemplates { get; set; }
        public DbSet<TerritorialRecognitionPlanEntity> TerritorialRecognitionPlans { get; set; }
        public DbSet<TerritorialRecognitionMilestoneEntity> TerritorialRecognitionMilestones { get; set; }

        // TreasuryGrant stores (replaces process-local engine state)
        public DbSet<TreasuryGrantEntity> TreasuryGrants { get; set; }
        public DbSet<TreasuryGrantMilestoneEntity> TreasuryGrantMilestones { get; set; }
        public DbSet<TreasuryGrantDisbursementEntity> TreasuryGrantDisbursements { get; set; }
        public DbSet<TreasuryAllocationBudgetEntity> TreasuryAllocationBudgets { get; set; }
        public DbSet<TreasuryAllocationLineEntity> TreasuryAllocationLines { get; set; }
        public DbSet<TreasuryCostOfCapitalEntity> TreasuryCostOfCapitalCalculations { get; set; }
        public DbSet<TreasuryGrantConfigEntity> TreasuryGrantEngineConfig { get; set; }

        // Recognition stores (ledger mappings, ops instructions, MT narratives, epoch)
        public DbSet<RecognitionEpochEntity> RecognitionEpochs { get; set; }
        public DbSet<RecognitionLedgerMappingEntity> RecognitionLedgerMappings { get; set; }
        public DbSet<RecognitionOpsInstructionEntity> RecognitionOpsInstructions { get; set; }
        public DbSet<RecognitionMtNarrativeEntity> RecognitionMtNarratives { get; set; }

        // IFICH durable state stores (replaces static ConcurrentDictionary state)
        public DbSet<IfichStateEntryEntity> IfichStateEntries { get; set; }
        public DbSet<IfichStateIndexEntity> IfichStateIndexes { get; set; }
        public DbSet<IfichSequenceEntity> IfichSequences { get; set; }

        // Liquidity.Oracle durable source registries
        public DbSet<LiquiditySourceRegistryEntity> LiquiditySourceRegistries { get; set; }

        // Bond management entities
        public DbSet<BondRecord> BondRecords { get; set; }

        // Crypto wallet and transaction entities
        public DbSet<CryptoWalletRecord> CryptoWallets { get; set; }
        public DbSet<CryptoTransactionRecord> CryptoTransactions { get; set; }
        public DbSet<CryptoBalanceRecord> CryptoBalances { get; set; }
        public DbSet<CryptoDepositAddressRecord> CryptoDepositAddresses { get; set; }
        public DbSet<CryptoExchangeQuoteRecord> CryptoExchangeQuotes { get; set; }
        public DbSet<CryptoStakingRecord> CryptoStakingRecords { get; set; }
        public DbSet<FabricCryptoRelayWithdrawalEntity> FabricCryptoRelayWithdrawals { get; set; }

        // Ops Control Plane entities (per KoreNet Ops Control Plane specification)
        public DbSet<TxnStateEntity> TxnStates { get; set; }
        public DbSet<TxnStateHistoryEntity> TxnStateHistory { get; set; }
        public DbSet<EventInboxEntity> EventInbox { get; set; }
        public DbSet<EventDedupeEntity> EventDedupe { get; set; }
        public DbSet<BankProfileEntity> BankProfiles { get; set; }
        public DbSet<BankFeedCursorEntity> BankFeedCursors { get; set; }
        public DbSet<SentinelRuleEntity> SentinelRules { get; set; }
        public DbSet<SentinelRuleExecutionEntity> SentinelRuleExecutions { get; set; }
        public DbSet<SentinelAnomalyEntity> SentinelAnomalies { get; set; }
        public DbSet<SentinelPendingTransactionEntity> SentinelPendingTransactions { get; set; }
        public DbSet<SentinelTransactionStateEntity> SentinelTransactionStates { get; set; }
        public DbSet<SentinelLockStateEntity> SentinelLockStates { get; set; }
        public DbSet<SentinelBalanceStateEntity> SentinelBalanceStates { get; set; }
        public DbSet<ApprovalRequestEntity> ApprovalRequests { get; set; }
        public DbSet<ApprovalStepEntity> ApprovalSteps { get; set; }
        public DbSet<ApprovalAuditHashEntity> ApprovalAuditHashes { get; set; }
        public DbSet<EvidencePackEntity> EvidencePacks { get; set; }
        public DbSet<NotificationOutboxEntity> NotificationOutbox { get; set; }
        public DbSet<EscalationRecordEntity> EscalationRecords { get; set; }

        // Post-Settlement Control entities
        public DbSet<PaymentEntity> Payments { get; set; }
        public DbSet<SettlementConfirmationEntity> SettlementConfirmations { get; set; }
        public DbSet<BankAckEntity> BankAcks { get; set; }
        public DbSet<PostingVisibilityEntity> PostingVisibilities { get; set; }
        public DbSet<PaymentStateTransitionEntity> PaymentStateTransitions { get; set; }
        public DbSet<PostSettlementTriggerEntity> PostSettlementTriggers { get; set; }
        public DbSet<PostSettlementEscalationEntity> PostSettlementEscalations { get; set; }
        public DbSet<PaymentStatusViewEntity> PaymentStatusViews { get; set; }

        // Dashboard entities (per Dashboard schema specification v1.0)
        public DbSet<TransactionCaseEntity> TransactionCases { get; set; }
        public DbSet<EscalationEventEntity> EscalationEvents { get; set; }

        // KoreOne Global Black Mastercard World Elite Card Issuance entities
        public DbSet<CardStockBatchEntity> CardStockBatches { get; set; }
        public DbSet<CardStockItemEntity> CardStockItems { get; set; }
        public DbSet<IssuedCardEntity> IssuedCards { get; set; }
        public DbSet<VirtualCardMirrorEntity> VirtualCardMirrors { get; set; }
        public DbSet<VaultInstrumentBindingEntity> VaultInstrumentBindings { get; set; }
        public DbSet<LimitsProfileEntity> LimitsProfiles { get; set; }
        public DbSet<CardIssuanceAuditEventEntity> CardIssuanceAuditEvents { get; set; }

        // Settlement Authority entities (per Settlement Authority System specification v7.7.7)
        public DbSet<SettlementAuthorityEventEntity> SettlementAuthorityEvents { get; set; }
        public DbSet<SettlementAuthorityBankAckEntity> SettlementAuthorityBankAcks { get; set; }
        public DbSet<SettlementAuthorityLedgerExposureEntity> SettlementAuthorityLedgerExposures { get; set; }
        public DbSet<SettlementAuthorityPostingAssertionEntity> SettlementAuthorityPostingAssertions { get; set; }
        public DbSet<SettlementAuthorityEvidencePackEntity> SettlementAuthorityEvidencePacks { get; set; }
        public DbSet<SettlementAuthorityRegulatorCaseEntity> SettlementAuthorityRegulatorCases { get; set; }
        public DbSet<SettlementAuthoritySentinelEscalationEntity> SettlementAuthoritySentinelEscalations { get; set; }
        public DbSet<SettlementAuthorityForceReleaseNoticeEntity> SettlementAuthorityForceReleaseNotices { get; set; }
        public DbSet<SettlementAuthorityWithdrawalPlanEntity> SettlementAuthorityWithdrawalPlans { get; set; }
        public DbSet<SettlementAuthorityWithdrawalPlanStepEntity> SettlementAuthorityWithdrawalPlanSteps { get; set; }
        public DbSet<SettlementAuthorityAuditHashEntity> SettlementAuthorityAuditHashes { get; set; }

        // Ledger Assertion & Release Engine entities (Version 7.7.7)
        public DbSet<LedgerTruthEventEntity> LedgerTruthEvents { get; set; }
        public DbSet<ShadowLedgerMappingEntity> ShadowLedgerMappings { get; set; }
        public DbSet<TreasuryOverridePostingEntity> TreasuryOverridePostings { get; set; }
        public DbSet<SentinelEnforcementActionEntity> SentinelEnforcementActions { get; set; }
        public DbSet<ForensicRegulatorPackEntity> ForensicRegulatorPacks { get; set; }

        // Omega Prompt - Foundational Invariants Layer (FIL) entities (Version 7.7.7)
        // Phase 1: Transcendental Compilation - Make invalid states impossible
        // Phase 2: Inevitability Wiring - Make convergence unavoidable
        // Core Axioms: No action without identity, No state change without authority,
        // No ledger entry without ownership, Acknowledged value cannot be suppressed
        public DbSet<Entities.Invariants.FoundationalInvariantEntity> FoundationalInvariants { get; set; }
        public DbSet<Entities.Invariants.InvariantViolationEntity> InvariantViolations { get; set; }
        public DbSet<Entities.Invariants.AxiomaticStateMachineEntity> AxiomaticStateMachines { get; set; }
        public DbSet<Entities.Invariants.AcknowledgementEventEntity> AcknowledgementEvents { get; set; }
        public DbSet<Entities.Invariants.ConvergenceObligationEntity> ConvergenceObligations { get; set; }

        // Microsoft Teams Integration entities (Version 7.7.7)
        // Per KoreNet Teams Integration specification for ops visibility, approvals, and escalations
        public DbSet<TeamsCaseEntity> TeamsCases { get; set; }
        public DbSet<TeamsApprovalEntity> TeamsApprovals { get; set; }
        public DbSet<TeamsApprovalDecisionEntity> TeamsApprovalDecisions { get; set; }
        public DbSet<TeamsAuditLogEntity> TeamsAuditLogs { get; set; }
        public DbSet<TeamsEscalationPackEntity> TeamsEscalationPacks { get; set; }

        // Treasury Crypto entities (Citi NY Treasury USD -> USDT TRC20 workflow)
        // Version 7.7.7 - Production Grade
        public DbSet<TreasuryCryptoPaymentIntentEntity> TreasuryCryptoPaymentIntents { get; set; }
        public DbSet<TreasuryCryptoFedwireDetailsEntity> TreasuryCryptoFedwireDetails { get; set; }
        public DbSet<TreasuryCryptoLiquidityCreditEntity> TreasuryCryptoLiquidityCredits { get; set; }
        public DbSet<TreasuryCryptoMarketOrderEntity> TreasuryCryptoMarketOrders { get; set; }
        public DbSet<TreasuryCryptoWithdrawalEntity> TreasuryCryptoWithdrawals { get; set; }
        public DbSet<TreasuryCryptoApprovalRecordEntity> TreasuryCryptoApprovalRecords { get; set; }
        public DbSet<TreasuryCryptoAuditTrailEntity> TreasuryCryptoAuditTrail { get; set; }
        public DbSet<TreasuryCryptoStateTransitionEntity> TreasuryCryptoStateTransitions { get; set; }
        // Treasury Crypto Purchase Workflow entities (Version 7.7.7)
        // Implements: Citi NY Treasury USD -> KoreNet -> Market Buy USDT -> Withdraw ERC20
        public DbSet<TreasuryPaymentIntentEntity> TreasuryPaymentIntents { get; set; }
        public DbSet<FedwireDetailsEntity> TreasuryFedwireDetails { get; set; }
        public DbSet<TreasuryLiquidityCreditEntity> TreasuryLiquidityCredits { get; set; }
        public DbSet<MarketOrderEntity> TreasuryMarketOrders { get; set; }
        public DbSet<TreasuryCryptoPurchaseWithdrawalEntity> TreasuryCryptoPurchaseWithdrawals { get; set; }
        public DbSet<TreasuryApprovalRecordEntity> TreasuryApprovalRecords { get; set; }
        public DbSet<TreasuryCryptoPurchaseAuditTrailEntity> TreasuryCryptoPurchaseAuditTrail { get; set; }
        public DbSet<WhitelistedWalletEntity> TreasuryWhitelistedWallets { get; set; }

        // Rail Sync + Matching + Reconciliation Control Plane entities (Version 7.7.7)
        // Per Rail Sync specification: Rail-agnostic, deterministic, survivable reconciliation
        public DbSet<CanonicalPaymentEntity> RailSyncCanonicalPayments { get; set; }
        public DbSet<ExternalEventEntity> RailSyncExternalEvents { get; set; }
        public DbSet<ArtifactLinkEntity> RailSyncArtifactLinks { get; set; }
        public DbSet<ReconciliationBreakEntity> RailSyncReconciliationBreaks { get; set; }
        public DbSet<IdempotencyKeyEntity> RailSyncIdempotencyKeys { get; set; }
        public DbSet<EvidenceBundleEntity> RailSyncEvidenceBundles { get; set; }
        public DbSet<ReversalEntity> RailSyncReversals { get; set; }

        // Regulatory Restriction entities (Version 7.7.8)
        // Per Global Restriction Removal Orchestrator specification
        // Sources: SARB, OFAC, ECB, Fed, and 9 bank datastores
        public DbSet<RegulatoryRestrictionEntity> RegulatoryRestrictions { get; set; }

        public DbSet<BankApplicationEntity> BankApplications { get; set; }
        public DbSet<BankApplicationDocumentEntity> BankApplicationDocuments { get; set; }
        public DbSet<BankApplicationStateTransitionEntity> BankApplicationStateTransitions { get; set; }
        public DbSet<BankApplicationAuditEventEntity> BankApplicationAuditEvents { get; set; }

        public DbSet<BankOnboardingLickSignatureEntity> BankOnboardingLickSignatures { get; set; }
        public DbSet<BankOnboardingUvCheckEntity> BankOnboardingUvChecks { get; set; }
        public DbSet<BankOnboardingCrossIntegrationEntity> BankOnboardingCrossIntegrations { get; set; }
        public DbSet<BankOnboardingOrchestrationStepEntity> BankOnboardingOrchestrationSteps { get; set; }
        public DbSet<BankOnboardingMonitoringEventEntity> BankOnboardingMonitoringEvents { get; set; }
        public DbSet<BankOnboardingValidationGateEntity> BankOnboardingValidationGates { get; set; }

        public DbSet<TenantProvisionEntity> TenantProvisions { get; set; }
        public DbSet<TenantCredentialEntity> TenantCredentials { get; set; }
        public DbSet<RailProvisionEntity> RailProvisions { get; set; }
        public DbSet<SettlementConfigurationEntity> SettlementConfigurations { get; set; }
        public DbSet<ConfigMapEntryEntity> ConfigMapEntries { get; set; }
        public DbSet<ModuleRegistrationEntity> ModuleRegistrations { get; set; }
        public DbSet<ReportSubscriptionEntity> ReportSubscriptions { get; set; }
        public DbSet<ReportArtifactEntity> ReportArtifacts { get; set; }
        public DbSet<SentinelChatConversationEntity> SentinelChatConversations { get; set; }
        public DbSet<SentinelChatMessageEntity> SentinelChatMessages { get; set; }
        public DbSet<SreSloDefinitionEntity> SreSloDefinitions { get; set; }
        public DbSet<SreMetricsSnapshotEntity> SreMetricsSnapshots { get; set; }
        public DbSet<RailMaturityScoreEntity> RailMaturityScores { get; set; }
        public DbSet<PlatformAuditTrailEntity> PlatformAuditTrail { get; set; }
        public DbSet<PlaybookDocumentEntity> PlaybookDocuments { get; set; }
        public DbSet<PlaybookAuditEntity> PlaybookAuditEntries { get; set; }

        // Partner Integration Platform - External partner onboarding, provisioning, and lifecycle (Version 7.7.7)
        public DbSet<PartnerApplicationEntity> PartnerApplications { get; set; }
        public DbSet<PartnerApplicationDocumentEntity> PartnerApplicationDocuments { get; set; }
        public DbSet<PartnerApplicationStateTransitionEntity> PartnerApplicationStateTransitions { get; set; }
        public DbSet<PartnerApplicationAuditEventEntity> PartnerApplicationAuditEvents { get; set; }
        public DbSet<PartnerVerificationResultEntity> PartnerVerificationResults { get; set; }
        public DbSet<PartnerEntity> Partners { get; set; }
        public DbSet<PartnerCredentialEntity> PartnerCredentials { get; set; }
        public DbSet<PartnerIntegrationEntity> PartnerIntegrations { get; set; }
        public DbSet<PartnerSyncEventEntity> PartnerSyncEvents { get; set; }
        public DbSet<PartnerMaturityScoreEntity> PartnerMaturityScores { get; set; }
        public DbSet<PartnerRiskAssessmentEntity> PartnerRiskAssessments { get; set; }
        public DbSet<PartnerAuditTrailEntity> PartnerAuditTrail { get; set; }
        public DbSet<PartnerComplianceMappingEntity> PartnerComplianceMappings { get; set; }
        public DbSet<PartnerMetricsSnapshotEntity> PartnerMetricsSnapshots { get; set; }

        // Partner Enhanced - LICK, UV, Cross-Integration, Orchestration, Monitoring (Version 7.7.7)
        public DbSet<PartnerLickSignatureEntity> PartnerLickSignatures { get; set; }
        public DbSet<PartnerUvCheckEntity> PartnerUvChecks { get; set; }
        public DbSet<PartnerCrossIntegrationEventEntity> PartnerCrossIntegrationEvents { get; set; }
        public DbSet<PartnerOrchestrationStepEntity> PartnerOrchestrationSteps { get; set; }
        public DbSet<PartnerMonitoringEventEntity> PartnerMonitoringEvents { get; set; }
        public DbSet<PartnerValidationGateEntity> PartnerValidationGates { get; set; }

        // Entity Integration Platform- Internal entity onboarding, provisioning, and lifecycle (Version 7.7.7)
        public DbSet<EntityApplicationEntity> EntityApplications { get; set; }
        public DbSet<EntityApplicationDocumentEntity> EntityApplicationDocuments { get; set; }
        public DbSet<EntityApplicationStateTransitionEntity> EntityApplicationStateTransitions { get; set; }
        public DbSet<EntityApplicationAuditEventEntity> EntityApplicationAuditEvents { get; set; }
        public DbSet<EntityVerificationResultEntity> EntityVerificationResults { get; set; }
        public DbSet<EntityEntity> Entities { get; set; }
        public DbSet<EntityCredentialEntity> EntityCredentials { get; set; }
        public DbSet<EntityIntegrationEntity> EntityIntegrations { get; set; }
        public DbSet<EntityRiskAssessmentEntity> EntityRiskAssessments { get; set; }
        public DbSet<EntityAuditTrailEntity> EntityAuditTrail { get; set; }
        public DbSet<EntityMetricsSnapshotEntity> EntityMetricsSnapshots { get; set; }
        public DbSet<EntityComplianceMappingEntity> EntityComplianceMappings { get; set; }
        public DbSet<EntityConfigVersionEntity> EntityConfigVersions { get; set; }
        public DbSet<EntityGovernancePolicyEntity> EntityGovernancePolicies { get; set; }
        public DbSet<EntitySecurityEventEntity> EntitySecurityEvents { get; set; }

        public DbSet<ZeroTrustPolicyEntity> ZeroTrustPolicies { get; set; }
        public DbSet<SecurityEventEntity> SecurityEvents { get; set; }
        public DbSet<CredentialLifecycleEntity> CredentialLifecycleEntries { get; set; }

        // Production Credential Registry - Regulatory licenses, SWIFT BICs, AP Numbers, Card BINs (Version 7.7.7)
        public DbSet<CredentialRegistry> CredentialRegistries { get; set; }
        public DbSet<SwiftBicConfiguration> SwiftBicConfigurations { get; set; }
        public DbSet<CardNetworkBin> CardNetworkBins { get; set; }
        public DbSet<EntityCredentialMap> EntityCredentialMaps { get; set; }

        public DbSet<RiskAssessmentEntity> RiskAssessments { get; set; }
        public DbSet<ThreatDefenseEventEntity> ThreatDefenseEvents { get; set; }
        public DbSet<CompliancePolicyEntity> CompliancePolicies { get; set; }
        public DbSet<OrchestrationEventEntity> OrchestrationEvents { get; set; }
        public DbSet<GovernanceAuditLogEntity> GovernanceAuditLogs { get; set; }
        public DbSet<ReliabilityEventEntity> ReliabilityEvents { get; set; }
        public DbSet<OptimizationRecommendationEntity> OptimizationRecommendations { get; set; }
        public DbSet<ValidationGateResultEntity> ValidationGateResults { get; set; }

        // Nation Onboarding Platform - Sovereign Country & Kingdom onboarding, provisioning, and governance (Version 7.7.7)
        public DbSet<CountryApplicationEntity> CountryApplications { get; set; }
        public DbSet<CountryApplicationDocumentEntity> CountryApplicationDocuments { get; set; }
        public DbSet<CountryApplicationStateTransitionEntity> CountryApplicationStateTransitions { get; set; }
        public DbSet<CountryApplicationAuditEventEntity> CountryApplicationAuditEvents { get; set; }
        public DbSet<KingdomApplicationEntity> KingdomApplications { get; set; }
        public DbSet<KingdomApplicationDocumentEntity> KingdomApplicationDocuments { get; set; }
        public DbSet<KingdomApplicationStateTransitionEntity> KingdomApplicationStateTransitions { get; set; }
        public DbSet<KingdomApplicationAuditEventEntity> KingdomApplicationAuditEvents { get; set; }
        public DbSet<NationTenantEntity> NationTenants { get; set; }
        public DbSet<NationTenantCredentialEntity> NationTenantCredentials { get; set; }
        public DbSet<NationTenantRoleEntity> NationTenantRoles { get; set; }
        public DbSet<NationTenantModuleEntity> NationTenantModules { get; set; }
        public DbSet<NationReportSubscriptionEntity> NationReportSubscriptions { get; set; }
        public DbSet<NationSovereignAuditLogEntity> NationSovereignAuditLog { get; set; }
        public DbSet<NationComplianceEvidenceEntity> NationComplianceEvidence { get; set; }
        public DbSet<NationOnboardingLickSignatureEntity> NationOnboardingLickSignatures { get; set; }
        public DbSet<NationOnboardingUvCheckEntity> NationOnboardingUvChecks { get; set; }
        public DbSet<NationOnboardingCrossIntegrationEntity> NationOnboardingCrossIntegrations { get; set; }
        public DbSet<NationOnboardingOrchestrationStepEntity> NationOnboardingOrchestrationSteps { get; set; }
        public DbSet<NationOnboardingMonitoringEventEntity> NationOnboardingMonitoringEvents { get; set; }
        public DbSet<NationOnboardingValidationGateEntity> NationOnboardingValidationGates { get; set; }

        // Asset Lifecycle Platform - Asset onboarding, lifecycle, liquidity, tokenisation, monetisation, risk, dissolution (Version 7.7.7)
        public DbSet<AssetEntity> Assets { get; set; }
        public DbSet<AssetApplicationEntity> AssetApplications { get; set; }
        public DbSet<AssetCapabilityContractEntity> AssetCapabilityContracts { get; set; }
        public DbSet<AssetLiquidityProfileEntity> AssetLiquidityProfiles { get; set; }
        public DbSet<AssetLiquidityEventEntity> AssetLiquidityEvents { get; set; }
        public DbSet<AssetDissolutionRecordEntity> AssetDissolutionRecords { get; set; }
        public DbSet<AssetIntegrationEntity> AssetIntegrations { get; set; }
        public DbSet<AssetReportingSubscriptionEntity> AssetReportingSubscriptions { get; set; }
        public DbSet<AssetRiskScoreEntity> AssetRiskScores { get; set; }
        public DbSet<AssetAuditLogEntity> AssetAuditLog { get; set; }
        public DbSet<AssetTokenisationRecordEntity> AssetTokenisationRecords { get; set; }
        public DbSet<AssetMonetisationRecordEntity> AssetMonetisationRecords { get; set; }
        public DbSet<AssetMonitoringEventEntity> AssetMonitoringEvents { get; set; }
        public DbSet<AssetNetworkTokenEntity> AssetNetworkTokens { get; set; }

        // SA Payments Global Reconciliation& Visibility Enforcement - GBCC Directive (Version 7.7.7)
        public DbSet<Entities.SAReconciliation.SAReconciliationRunEntity> SAReconciliationRuns { get; set; }

        // Treasury Transfer Orchestrator EF entities (Version 7.7.7)
        public DbSet<TreasuryTransferInstructionEntity> TreasuryTransferInstructions { get; set; }
        public DbSet<TreasuryTransferEventEntity> TreasuryTransferEvents { get; set; }
        public DbSet<TreasuryTransferAuditArtifactEntity> TreasuryTransferAuditArtifacts { get; set; }

        // Dead Man Switch persistent storage (Version 7.7.7)
        public DbSet<DeadManSwitchConfigEntity> DeadManSwitchConfigs { get; set; }
        public DbSet<DeadManSwitchCheckInEntity> DeadManSwitchCheckIns { get; set; }

        // S.A.T.O.S.H.I. Settlement Engine persistent storage (Version 7.7.7)
        public DbSet<SatoshiSettlementTransactionEntity> SatoshiSettlementTransactions { get; set; }
        public DbSet<SatoshiSettlementEventEntity> SatoshiSettlementEvents { get; set; }
        public DbSet<SatoshiIdempotencyCacheEntity> SatoshiIdempotencyCache { get; set; }

        // KoreNation Genesis Orchestrator persistent storage (Version 7.7.7)
        public DbSet<KoreNationGenesisContextEntity> KoreNationGenesisContexts { get; set; }
        public DbSet<KoreNationGenesisTransitionEntity> KoreNationGenesisTransitions { get; set; }
        public DbSet<KoreNationGenesisParticipantEntity> KoreNationGenesisParticipants { get; set; }
        public DbSet<KoreNationGenesisIdempotencyCacheEntity> KoreNationGenesisIdempotencyCache { get; set; }

        // Unified Onboarding Orchestrator - Cross-entity onboarding, negotiation, and governance (Version 7.7.7)
        public DbSet<OnboardingCaseEntity> OnboardingCases { get; set; }
        public DbSet<OnboardingStateEventEntity> OnboardingStateEvents { get; set; }
        public DbSet<OnboardingArtifactEntity> OnboardingArtifacts { get; set; }
        public DbSet<OnboardingApprovalEntity> OnboardingApprovals { get; set; }
        public DbSet<OnboardingTaskEntity> OnboardingTasks { get; set; }

        // KoreNet Connectivity Core persistent storage (Version 7.7.7)
        public DbSet<KoreNetNodeEntity> KoreNetNodes { get; set; }
        public DbSet<KoreNetSessionEntity> KoreNetSessions { get; set; }
        public DbSet<KoreNetCorridorEntity> KoreNetCorridors { get; set; }
        public DbSet<KoreNetConnectivityIdempotencyCacheEntity> KoreNetConnectivityIdempotencyCache { get; set; }

        // Unified Audit Trail persistent storage (Version 7.7.7)
        public DbSet<UnifiedAuditEntryEntity> UnifiedAuditEntries { get; set; }

        // Ledger Service persistent storage (Version 7.7.7)
        public DbSet<LedgerEntryEntity> ShadowLedgerEntries { get; set; }
        public DbSet<LedgerFrozenKoreIdEntity> LedgerFrozenKoreIds { get; set; }

        // SettlementTruth service state persistence (Version 7.7.7)
        public DbSet<TreasuryBypassRequestEntity> TreasuryBypassRequests { get; set; }
        public DbSet<TreasuryBypassResultEntity> TreasuryBypassResults { get; set; }
        public DbSet<PasaRailSyncStateEntity> PasaRailSyncStates { get; set; }
        public DbSet<PasaRailCrossingStateEntity> PasaRailCrossingStates { get; set; }
        public DbSet<PasaBridgeSubmissionStateEntity> PasaBridgeSubmissionStates { get; set; }
        public DbSet<CreditLineGovernanceRuleEntity> CreditLineGovernanceRules { get; set; }
        public DbSet<BridgeCreditApprovalEntity> BridgeCreditApprovals { get; set; }
        public DbSet<SettlementProvenTimeEntity> SettlementProvenTimes { get; set; }
        public DbSet<AfricanRailCrossingStateEntity> AfricanRailCrossingStates { get; set; }
        public DbSet<GatewayOverrideEntity> GatewayOverrides { get; set; }

        // Tolerant parse for the free-text BankAccountPairings.Jurisdiction column
        // (enum names, numeric strings and legacy values on both providers).
        private static JurisdictionType ParseJurisdiction(string? value)
            => Enum.TryParse<JurisdictionType>(value, true, out var parsed)
                ? parsed
                : JurisdictionType.Unknown;

        protected override void OnModelCreating(ModelBuilder model)
        {
            // Module fold-in configurations (Data/Configuration/*Configurations.cs)
            // carry keys, table mappings and indexes for the folded-in module
            // entities. Without this the model fails to build — those entities are
            // declared via DbSet on the FabricDbContext.* partials.
            model.ApplyConfigurationsFromAssembly(typeof(FabricDbContext).Assembly);

            // Azure SQL is the sole provider: JSON/array storage maps to
            // nvarchar(max) (EF serialises primitive collections); unqualified
            // entities land in the `fabric` schema rather than dbo.
            var jsonColumnType = "nvarchar(max)";
            var textArrayColumnType = "nvarchar(max)";
            var textColumnType = "nvarchar(max)";
            model.HasDefaultSchema("fabric");
            // Escrow tables are shared Fabric persistence. Their maps deliberately target
            // the existing escrow schema; repository defaults must not relocate them to fabric.
            model.ApplyConfiguration(new Fabric.Data.Data.Configuration.EscrowEntityConfiguration());
            model.ApplyConfiguration(new Fabric.Data.Data.Configuration.ConditionEntityConfiguration());
            model.ApplyConfiguration(new Fabric.Data.Data.Configuration.SignatureEntityConfiguration());
            model.ApplyConfiguration(new Fabric.Data.Data.Configuration.DisputeEntityConfiguration());
            model.ApplyConfiguration(new Fabric.Data.Data.Configuration.AnchorEntityConfiguration());

            model.Entity<SequenceRecord>()
                 .HasKey(s => new { s.Type, s.MonthYear });

            model.Entity<VaultRecord>()
                .HasKey(v => v.Id);

            model.Entity<VaultRecord>()
                .Property(v => v.Id)
                .HasMaxLength(450);

            // Empty-set defaults: a NULL array fails materialisation into the
            // non-nullable string[] properties and takes the whole vault list down.
            // SQL Server stores the EF primitive-collection JSON column.
            void ConfigureStringArray(System.Linq.Expressions.Expression<Func<VaultRecord, string[]>> selector)
            {
                model.Entity<VaultRecord>().Property(selector).HasDefaultValueSql("'[]'");
            }
            ConfigureStringArray(e => e.AuthorizedSigners);
            ConfigureStringArray(e => e.PairedWallets);
            ConfigureStringArray(e => e.IssuedCards);
            ConfigureStringArray(e => e.SecondaryCustodians);
            ConfigureStringArray(e => e.JointOwners);
            ConfigureStringArray(e => e.IntegrationTags);

            // ── VaultBalance ──────────────────────────────────────────────────────
            model.Entity<VaultBalance>(b =>
            {
                b.HasKey(v => v.VaultId);
                b.Property(v => v.VaultId).HasMaxLength(50);
                b.Property(v => v.Currency).HasMaxLength(10).IsRequired();
                b.Property(v => v.AvailableBalance).HasColumnType("decimal(18,2)").IsRequired();
                b.Property(v => v.ReservedBalance).HasColumnType("decimal(18,2)").IsRequired();
                b.ToTable(t => t.HasCheckConstraint(
                    "CK_VaultBalances_NonNegative",
                    "\"AvailableBalance\" >= 0 AND \"ReservedBalance\" >= 0"));
            });

            // ── TreasuryReservation indexes ────────────────────────────────────────
            model.Entity<TreasuryReservation>(b =>
            {
                b.HasIndex(r => r.IdempotencyKey).IsUnique()
                    .HasDatabaseName("IX_TreasuryReservations_IdempotencyKey");
                b.HasIndex(r => new { r.VaultId, r.Status, r.ExpiresAt })
                    .HasDatabaseName("IX_TreasuryReservations_VaultId_Status_ExpiresAt");
                b.HasIndex(r => new { r.VaultId, r.CreatedAt })
                    .HasDatabaseName("IX_TreasuryReservations_VaultId_CreatedAt");
            });

            // ── BlackscreenAttestations indexes ───────────────────────────────────
            model.Entity<BlackscreenAttestationRecord>(b =>
            {
                b.HasIndex(a => a.KoreId)
                    .HasDatabaseName("IX_BlackscreenAttestations_KoreId");
                b.HasIndex(a => a.Uetr)
                    .HasDatabaseName("IX_BlackscreenAttestations_Uetr");
                b.HasIndex(a => a.RegisteredAt)
                    .HasDatabaseName("IX_BlackscreenAttestations_RegisteredAt");
            });


            model.Entity<BankAccountPairing>()
                .HasKey(b => b.Id);

            model.Entity<BankAccountPairing>()
                .Property(b => b.Id)
                .HasMaxLength(34);

            model.Entity<BankAccountPairing>()
                .Property(b => b.VaultId)
                .HasMaxLength(34);

            model.Entity<BankAccountPairing>()
                .Property(e => e.AuthorizedSigners)
                .HasColumnType(textColumnType)
                .HasConversion(
                    v => string.Join(",", v),
                    v => string.IsNullOrEmpty(v) ? Array.Empty<string>() : v.Split(',', StringSplitOptions.RemoveEmptyEntries));

            // The live column is a free-text varchar carrying enum names, numeric
            // strings and legacy values ("NETHERLANDS", "ZA") on both providers.
            // Tolerant parse keeps reads alive; unmapped values surface as Unknown.
            model.Entity<BankAccountPairing>()
                .Property(e => e.Jurisdiction)
                .HasMaxLength(50)
                .HasConversion(
                    v => v.ToString(),
                    v => ParseJurisdiction(v));

            model.Entity<BankAccountPairing>()
                .HasOne(b => b.Vault)
                .WithMany()
                .HasForeignKey(b => b.VaultId);

            model.Entity<IdentityRecord>()
                .HasKey(i => i.Id);

            model.Entity<IdentityRecord>()
                .Property(i => i.Id)
                .HasMaxLength(34);

            model.Entity<KoreGuidRegistry>()
                .HasKey(k => k.DisplayId);

            model.Entity<KoreGuidRegistry>()
                .Property(k => k.DisplayId)
                .HasMaxLength(34);

            model.Entity<KoreSequence>()
                 .HasKey(s => new { s.MonthYear, s.CurrentType, s.Treasury, s.Network, s.Currency });

            model.Entity<VaultRecord>()
                .ToTable(v => v.HasCheckConstraint("CK_Vault_Limits_Positive",
                    "WeeklyLimit > 0 AND DailyLimit > 0 AND PerTxLimit > 0"));

            model.Entity<BankAccountPairing>()
                .ToTable(b => b.HasCheckConstraint("CK_Banking_Features_Valid",
                    "EscrowEnabled IN (0,1) AND LedgerSyncEnabled IN (0,1) AND STPEnabled IN (0,1)"));

            model.Entity<VaultRecord>()
                .ToTable(v => v.HasCheckConstraint("CK_Vault_Amount_Ceiling",
                    "WeeklyLimit <= 10000000 AND DailyLimit <= 2000000"));
            model.Entity<ULLSnapshotEntity>(b =>
            {
                b.HasKey(e => e.Id);
                b.Property(p => p.UllValue).HasPrecision(38, 18);
                b.Property(p => p.Aggregated).HasPrecision(38, 18);
                b.Property(p => p.SnapshotAt).HasColumnName("SnapshotAt");
                b.Property(p => p.VaultId).HasMaxLength(100);
            });

            model.Entity<TreasuryPidCode>()
                .HasKey(t => t.Id);

            model.Entity<TreasuryPidCode>()
                .Property(t => t.Id)
                .HasMaxLength(34);

            model.Entity<ProductionUserRecord>()
                .HasKey(p => p.UserId);

            model.Entity<ProductionUserRecord>()
                .HasIndex(p => p.Username)
                .IsUnique();

            model.Entity<ProductionUserRecord>()
                .HasIndex(p => p.SandboxUserId);

            model.Entity<ProductionUserRecord>()
                .HasIndex(p => p.AssociatedVaultId);

            model.Entity<UserMigrationHistoryRecord>()
                .HasKey(m => m.Id);

            model.Entity<UserMigrationHistoryRecord>()
                .HasIndex(m => m.MigrationId);

            model.Entity<UserMigrationHistoryRecord>()
                .HasIndex(m => new { m.SandboxUserId, m.ProductionUserId });

            model.Entity<MigrationNotificationRecord>()
                .HasKey(n => n.Id);

            model.Entity<MigrationNotificationRecord>()
                .HasIndex(n => n.MigrationId);

            model.Entity<MigrationNotificationRecord>()
                .HasIndex(n => new { n.Status, n.CreatedAt });

            model.Entity<CardRecord>()
                .ToTable("CardRecords")
                .HasKey(c => c.Id);

            model.Entity<CardRecord>()
                .Property(c => c.Id)
                .HasColumnName("Id");

            model.Entity<CardRecord>()
                .HasIndex(c => c.CardNumberHash)
                .IsUnique();

            model.Entity<CardRecord>()
                .HasIndex(c => c.VaultId);

            // Money columns are decimal/numeric on both providers; CLR stays double.
            model.Entity<CardRecord>()
                .Property(c => c.DailyLimit)
                .HasConversion(v => (decimal?)v, v => (double?)v);

            model.Entity<CardRecord>()
                .Property(c => c.MonthlyLimit)
                .HasConversion(v => (decimal?)v, v => (double?)v);

            model.Entity<CardVaultPairing>()
                .ToTable("CardVaultPairings")
                .HasKey(p => p.Id);

            model.Entity<CardVaultPairing>()
                .HasIndex(p => p.CardId);

            model.Entity<CardVaultPairing>()
                .HasIndex(p => p.VaultId);

            model.Entity<CardVaultPairing>()
                .HasIndex(p => new { p.CardId, p.VaultId });

            model.Entity<CardTransaction>()
                .ToTable("CardTransactions")
                .HasKey(t => t.Id);

            model.Entity<CardTransaction>()
                .Property(t => t.Id)
                .HasMaxLength(34);

            model.Entity<CardTransaction>()
                .HasIndex(t => t.CardId);

            model.Entity<CardTransaction>()
                .HasIndex(t => t.VaultId);

            model.Entity<CardTransaction>()
                .HasIndex(t => t.SettlementId);

            model.Entity<CardTransaction>()
                .HasIndex(t => t.TransactionStatus);

            model.Entity<CardTransaction>()
                .HasIndex(t => t.CreatedAt);

            model.Entity<CardTransaction>()
                .Property(t => t.Amount)
                .HasConversion(v => (decimal)v, v => (double)v);

            model.Entity<ULLComplianceBroadcastEntity>()
                .HasKey(b => b.Id);

            model.Entity<ULLComplianceBroadcastEntity>()
                .HasIndex(b => b.BroadcastId)
                .IsUnique();

            model.Entity<ULLComplianceBroadcastEntity>()
                .HasIndex(b => b.EntityId);

            model.Entity<ULLComplianceBroadcastEntity>()
                .HasIndex(b => b.Timestamp);

            model.Entity<ULLComplianceBroadcastEntity>()
                .HasIndex(b => new { b.EntityId, b.Timestamp });

            model.Entity<ULLComplianceBroadcastEntity>()
                .HasIndex(b => b.KYCStatus);

            model.Entity<ULLComplianceBroadcastEntity>()
                .HasIndex(b => b.AMLStatus);

            model.Entity<ULLComplianceBroadcastEntity>()
                .HasIndex(b => b.OFACScreeningStatus);

            model.Entity<UccFilingRecord>()
                .HasKey(u => u.Id);

            model.Entity<UccFilingRecord>()
                .HasIndex(u => u.VaultId);

            model.Entity<UccFilingRecord>()
                .HasIndex(u => u.FilingNumber);

            model.Entity<UccFilingRecord>()
                .HasIndex(u => u.Status);

            model.Entity<UccFilingRecord>()
                .HasIndex(u => u.VerificationStatus);

            model.Entity<UccFilingRecord>()
                .HasIndex(u => new { u.VaultId, u.Status });

            model.Entity<UccFilingRecord>()
                .HasOne(u => u.Vault)
                .WithMany()
                .HasForeignKey(u => u.VaultId)
                .OnDelete(DeleteBehavior.Restrict);

            model.Entity<UccFilingRecord>()
                .Property(u => u.CollateralValue)
                .HasPrecision(38, 2);

            model.Entity<UccFilingRecord>()
                .Property(u => u.M1Value)
                .HasPrecision(38, 2);

            model.Entity<UccFilingRecord>()
                .Property(u => u.M0Value)
                .HasPrecision(38, 2);

            model.Entity<UccFilingRecord>()
                .Property(u => u.M00Value)
                .HasPrecision(38, 2);

            model.Entity<NostroAccountEntity>()
                .HasKey(n => n.NostroAccountId);

            model.Entity<NostroAccountEntity>()
                .HasIndex(n => n.VaultId);

            model.Entity<NostroAccountEntity>()
                .HasIndex(n => n.SwiftCode);

            model.Entity<NostroAccountEntity>()
                .HasIndex(n => new { n.VaultId, n.Currency });

            model.Entity<GlAccountMappingEntity>()
                .HasIndex(g => new { g.MappingType, g.Currency, g.IsActive });

            model.Entity<GlAccountMappingEntity>()
                .HasIndex(g => new { g.PaymentReference, g.Currency, g.IsActive });

            model.Entity<GlAccountMappingEntity>()
                .HasIndex(g => new { g.BankCode, g.Currency, g.IsActive });

            model.Entity<NostroPaymentAuthorizationEntity>()
                .HasKey(a => a.AuthorizationId);

            model.Entity<NostroPaymentAuthorizationEntity>()
                .HasIndex(a => a.VaultId);

            model.Entity<NostroPaymentAuthorizationEntity>()
                .HasIndex(a => a.NostroAccountId);

            model.Entity<NostroPaymentAuthorizationEntity>()
                .HasIndex(a => new { a.VaultId, a.IsActive });

            model.Entity<NostroTransactionEntity>()
                .HasKey(t => t.TransactionId);

            model.Entity<NostroTransactionEntity>()
                .HasIndex(t => t.PaymentId);

            model.Entity<NostroTransactionEntity>()
                .HasIndex(t => t.UETR);

            model.Entity<NostroTransactionEntity>()
                .HasIndex(t => t.SourceVaultId);

            model.Entity<NostroTransactionEntity>()
                .HasIndex(t => t.TargetNostroAccountId);

            model.Entity<NostroTransactionEntity>()
                .HasIndex(t => t.Status);

            model.Entity<VaultForcedCreditEntity>()
                .HasKey(f => f.Id);

            model.Entity<VaultForcedCreditEntity>()
                .HasIndex(f => f.VaultId);

            model.Entity<VaultForcedCreditEntity>()
                .HasIndex(f => f.CorrelationId)
                .IsUnique();

            model.Entity<VaultForcedCreditEntity>()
                .HasIndex(f => f.Uetr);

            model.Entity<VaultForcedCreditEntity>()
                .HasIndex(f => f.Status);

            model.Entity<VaultForcedCreditEntity>()
                .HasIndex(f => f.Classification);

            model.Entity<VaultForcedCreditEntity>()
                .HasIndex(f => f.CreatedAt);

            model.Entity<VaultForcedCreditEntity>()
                .HasIndex(f => f.TargetBankName);

            model.Entity<VaultForcedCreditEntity>()
                .HasIndex(f => f.Currency);

            model.Entity<VaultForcedCreditEntity>()
                .HasIndex(f => new { f.VaultId, f.Status });

            model.Entity<VaultForcedCreditEntity>()
                .HasIndex(f => new { f.CreatedAt, f.Status });

            model.Entity<VaultForcedCreditEntity>()
                .Property(f => f.Amount)
                .HasPrecision(18, 2);

            // AuditVisibilityRepair configuration
            model.Entity<AuditVisibilityRepairEntity>()
                .HasKey(a => a.Id);

            model.Entity<AuditVisibilityRepairEntity>()
                .HasIndex(a => a.RepairJobId);

            model.Entity<AuditVisibilityRepairEntity>()
                .HasIndex(a => a.TargetEntityId);

            model.Entity<AuditVisibilityRepairEntity>()
                .HasIndex(a => a.KoreId);

            model.Entity<AuditVisibilityRepairEntity>()
                .HasIndex(a => a.Uetr);

            model.Entity<AuditVisibilityRepairEntity>()
                .HasIndex(a => a.VaultId);

            model.Entity<AuditVisibilityRepairEntity>()
                .HasIndex(a => a.BankCode);

            model.Entity<AuditVisibilityRepairEntity>()
                .HasIndex(a => a.CreatedAt);

            model.Entity<AuditVisibilityRepairEntity>()
                .HasIndex(a => a.IdempotencyKey)
                .IsUnique()
                .HasFilter("[idempotency_key] IS NOT NULL");

            model.Entity<AuditVisibilityRepairEntity>()
                .HasIndex(a => new { a.TargetEntityType, a.TargetEntityId });

            model.Entity<AuditVisibilityRepairEntity>()
                .HasIndex(a => new { a.OperationType, a.CreatedAt });

            model.Entity<AuditVisibilityRepairEntity>()
                .Property(a => a.Amount)
                .HasPrecision(18, 2);

            // KoreIdAnchor configuration
            model.Entity<KoreIdAnchorEntity>()
                .HasKey(k => k.Id);

            model.Entity<KoreIdAnchorEntity>()
                .HasIndex(k => k.KoreId);

            model.Entity<KoreIdAnchorEntity>()
                .HasIndex(k => k.VaultId);

            model.Entity<KoreIdAnchorEntity>()
                .HasIndex(k => k.LedgerAccountId);

            model.Entity<KoreIdAnchorEntity>()
                .HasIndex(k => k.BeneficiaryId);

            model.Entity<KoreIdAnchorEntity>()
                .HasIndex(k => k.Uetr);

            model.Entity<KoreIdAnchorEntity>()
                .HasIndex(k => k.Mt103Reference);

            model.Entity<KoreIdAnchorEntity>()
                .HasIndex(k => k.Iso20022MsgId);

            model.Entity<KoreIdAnchorEntity>()
                .HasIndex(k => k.PaymentId);

            model.Entity<KoreIdAnchorEntity>()
                .HasIndex(k => k.AnchorStatus);

            model.Entity<KoreIdAnchorEntity>()
                .HasIndex(k => k.CreatedAt);

            model.Entity<KoreIdAnchorEntity>()
                .HasIndex(k => new { k.KoreId, k.VaultId });

            model.Entity<KoreIdAnchorEntity>()
                .HasIndex(k => new { k.Uetr, k.KoreId });

            model.Entity<KoreIdAnchorEntity>()
                .Property(k => k.Amount)
                .HasPrecision(18, 2);

            // Beneficiary configuration
            model.Entity<BeneficiaryEntity>()
                .HasKey(b => b.Id);

            model.Entity<BeneficiaryEntity>()
                .HasIndex(b => b.BeneficiaryId)
                .IsUnique();

            model.Entity<BeneficiaryEntity>()
                .HasIndex(b => b.BeneficiaryName);

            model.Entity<BeneficiaryEntity>()
                .HasIndex(b => b.AccountNumber);

            model.Entity<BeneficiaryEntity>()
                .HasIndex(b => b.Iban);

            model.Entity<BeneficiaryEntity>()
                .HasIndex(b => b.SwiftCode);

            model.Entity<BeneficiaryEntity>()
                .HasIndex(b => b.KoreId);

            model.Entity<BeneficiaryEntity>()
                .HasIndex(b => b.VaultId);

            model.Entity<BeneficiaryEntity>()
                .HasIndex(b => b.KycStatus);

            model.Entity<BeneficiaryEntity>()
                .HasIndex(b => b.AmlStatus);

            model.Entity<BeneficiaryEntity>()
                .HasIndex(b => b.IsActive);

            model.Entity<BeneficiaryEntity>()
                .HasIndex(b => b.CreatedAt);

            model.Entity<BeneficiaryEntity>()
                .HasIndex(b => b.CountryCode);

            // AuditLedgerReAnchor configuration
            model.Entity<AuditLedgerReAnchorEntity>()
                .HasKey(a => a.Id);

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => a.ReanchorJobId);

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => a.SourceTable);

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => a.SourceRecordId);

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => a.KoreId);

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => a.VaultId);

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => a.BeneficiaryId);

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => a.Uetr);

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => a.AnomalyType);

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => a.Success);

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => a.CreatedAt);

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => a.IdempotencyKey)
                .IsUnique()
                .HasFilter("[idempotency_key] IS NOT NULL");

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => new { a.SourceTable, a.SourceRecordId });

            model.Entity<AuditLedgerReAnchorEntity>()
                .HasIndex(a => new { a.OperationType, a.CreatedAt });

            model.Entity<AuditLedgerReAnchorEntity>()
                .Property(a => a.Amount)
                .HasPrecision(18, 2);

            // KRPTTrigger configuration
            model.Entity<KRPTTriggerEntity>()
                .HasKey(k => k.Id);

            model.Entity<KRPTTriggerEntity>()
                .HasIndex(k => k.TriggerId)
                .IsUnique();

            model.Entity<KRPTTriggerEntity>()
                .HasIndex(k => k.Name);

            model.Entity<KRPTTriggerEntity>()
                .HasIndex(k => k.TriggerType);

            model.Entity<KRPTTriggerEntity>()
                .HasIndex(k => k.VaultId);

            model.Entity<KRPTTriggerEntity>()
                .HasIndex(k => k.EnvironmentId);

            model.Entity<KRPTTriggerEntity>()
                .HasIndex(k => k.IncidentId);

            model.Entity<KRPTTriggerEntity>()
                .HasIndex(k => k.SentinelOperatorId);

            model.Entity<KRPTTriggerEntity>()
                .HasIndex(k => k.IsActive);

            model.Entity<KRPTTriggerEntity>()
                .HasIndex(k => k.IsArchived);

            model.Entity<KRPTTriggerEntity>()
                .HasIndex(k => k.CreatedAt);

            model.Entity<KRPTTriggerEntity>()
                .HasIndex(k => new { k.IsActive, k.IsArchived });

            model.Entity<KRPTTriggerEntity>()
                .HasIndex(k => new { k.VaultId, k.IsActive });

            // KRPTEvent configuration
            model.Entity<KRPTEventEntity>()
                .HasKey(e => e.Id);

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => e.EventId)
                .IsUnique();

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => e.TriggerId);

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => e.EventType);

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => e.VaultId);

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => e.EnvironmentId);

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => e.IncidentId);

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => e.SentinelOperatorId);

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => e.Status);

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => e.IsArchived);

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => e.RaisedAtUtc);

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => e.CreatedAt);

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => new { e.TriggerId, e.Status });

            model.Entity<KRPTEventEntity>()
                .HasIndex(e => new { e.IsArchived, e.RaisedAtUtc });

            // KRPTQueue configuration
            model.Entity<KRPTQueueEntity>()
                .HasKey(q => q.Id);

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => q.QueueItemId)
                .IsUnique();

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => q.TriggerId);

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => q.EventId);

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => q.ActionType);

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => q.Priority);

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => q.VaultId);

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => q.EnvironmentId);

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => q.SentinelOperatorId);

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => q.Status);

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => q.IsArchived);

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => q.ScheduledAt);

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => q.CreatedAt);

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => new { q.Status, q.Priority, q.ScheduledAt });

            model.Entity<KRPTQueueEntity>()
                .HasIndex(q => new { q.IsArchived, q.Status });

            // KRPTArchive configuration
            model.Entity<KRPTArchiveEntity>()
                .HasKey(a => a.Id);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.ArchiveId)
                .IsUnique();

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.OriginalId);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.OriginalRecordId);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.RecordType);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.TriggerId);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.EventId);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.QueueItemId);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.VaultId);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.EnvironmentId);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.SentinelOperatorId);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.ArchiveCategory);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.ArchivedAt);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => a.CleanupJobId);

            model.Entity<KRPTArchiveEntity>()
                .HasIndex(a => new { a.RecordType, a.ArchivedAt });

            // SentinelOperator configuration
            model.Entity<SentinelOperatorEntity>()
                .HasKey(s => s.Id);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.OperatorId)
                .IsUnique();

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.OperatorName);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.Email);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.OperatorType);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.Role);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.KoreIdentityId);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.AzurePrincipalId);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.AppRegistrationId);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.ServicePrincipalId);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.IsActive);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.IsAuthorized);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.IsCanonicalAllowed);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => s.CreatedAt);

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => new { s.IsActive, s.IsAuthorized });

            model.Entity<SentinelOperatorEntity>()
                .HasIndex(s => new { s.Role, s.IsActive });

            // AuditSentinelOperator configuration
            model.Entity<AuditSentinelOperatorEntity>()
                .HasKey(a => a.Id);

            model.Entity<AuditSentinelOperatorEntity>()
                .HasIndex(a => a.AuditId)
                .IsUnique();

            model.Entity<AuditSentinelOperatorEntity>()
                .HasIndex(a => a.PruneJobId);

            model.Entity<AuditSentinelOperatorEntity>()
                .HasIndex(a => a.OperatorId);

            model.Entity<AuditSentinelOperatorEntity>()
                .HasIndex(a => a.OperatorName);

            model.Entity<AuditSentinelOperatorEntity>()
                .HasIndex(a => a.ActionType);

            model.Entity<AuditSentinelOperatorEntity>()
                .HasIndex(a => a.PerformedBy);

            model.Entity<AuditSentinelOperatorEntity>()
                .HasIndex(a => a.Success);

            model.Entity<AuditSentinelOperatorEntity>()
                .HasIndex(a => a.IsDryRun);

            model.Entity<AuditSentinelOperatorEntity>()
                .HasIndex(a => a.CreatedAt);

            model.Entity<AuditSentinelOperatorEntity>()
                .HasIndex(a => new { a.OperatorId, a.ActionType });

            model.Entity<AuditSentinelOperatorEntity>()
                .HasIndex(a => new { a.PruneJobId, a.CreatedAt });

            // Sentinel Live Monitor State configuration
            model.Entity<SentinelLiveMonitorStateEntity>()
                .HasKey(s => s.Id);

            model.Entity<SentinelLiveMonitorStateEntity>()
                .HasIndex(s => s.StateId)
                .IsUnique();

            model.Entity<SentinelLiveMonitorStateEntity>()
                .HasIndex(s => s.Timestamp);

            model.Entity<SentinelLiveMonitorStateEntity>()
                .HasIndex(s => s.HealthStatus);

            model.Entity<SentinelLiveMonitorStateEntity>()
                .HasIndex(s => s.MonitorMode);

            // Sentinel Live Monitor Alert configuration
            model.Entity<SentinelLiveMonitorAlertEntity>()
                .HasKey(a => a.Id);

            model.Entity<SentinelLiveMonitorAlertEntity>()
                .HasIndex(a => a.AlertId)
                .IsUnique();

            model.Entity<SentinelLiveMonitorAlertEntity>()
                .HasIndex(a => a.Condition);

            model.Entity<SentinelLiveMonitorAlertEntity>()
                .HasIndex(a => a.IsActive);

            model.Entity<SentinelLiveMonitorAlertEntity>()
                .HasIndex(a => a.CorrelationId);

            model.Entity<SentinelLiveMonitorAlertEntity>()
                .HasIndex(a => a.VaultId);

            model.Entity<SentinelLiveMonitorAlertEntity>()
                .HasIndex(a => a.RaisedAt);

            model.Entity<SentinelLiveMonitorAlertEntity>()
                .HasIndex(a => new { a.Condition, a.IsActive });

            // Sentinel Live Monitor Artifact configuration
            model.Entity<SentinelLiveMonitorArtifactEntity>()
                .HasKey(a => a.Id);

            model.Entity<SentinelLiveMonitorArtifactEntity>()
                .HasIndex(a => a.ArtifactId)
                .IsUnique();

            model.Entity<SentinelLiveMonitorArtifactEntity>()
                .HasIndex(a => a.ArtifactType);

            model.Entity<SentinelLiveMonitorArtifactEntity>()
                .HasIndex(a => a.CorrelationId);

            model.Entity<SentinelLiveMonitorArtifactEntity>()
                .HasIndex(a => a.VaultId);

            model.Entity<SentinelLiveMonitorArtifactEntity>()
                .HasIndex(a => a.CollectedAt);

            model.Entity<SentinelLiveMonitorArtifactEntity>()
                .HasIndex(a => new { a.ArtifactType, a.CollectedAt });

            // Sentinel Live Monitor Recovery configuration
            model.Entity<SentinelLiveMonitorRecoveryEntity>()
                .HasKey(r => r.Id);

            model.Entity<SentinelLiveMonitorRecoveryEntity>()
                .HasIndex(r => r.RecoveryId)
                .IsUnique();

            model.Entity<SentinelLiveMonitorRecoveryEntity>()
                .HasIndex(r => r.TriggeringCondition);

            model.Entity<SentinelLiveMonitorRecoveryEntity>()
                .HasIndex(r => r.Status);

            model.Entity<SentinelLiveMonitorRecoveryEntity>()
                .HasIndex(r => r.TriggeringAlertId);

            model.Entity<SentinelLiveMonitorRecoveryEntity>()
                .HasIndex(r => r.StartedAt);

            model.Entity<SentinelLiveMonitorRecoveryEntity>()
                .HasIndex(r => new { r.TriggeringCondition, r.Status });

            // Sentinel Live Monitor Downstream System configuration
            model.Entity<SentinelLiveMonitorDownstreamSystemEntity>()
                .HasKey(d => d.Id);

            model.Entity<SentinelLiveMonitorDownstreamSystemEntity>()
                .HasIndex(d => d.SystemId)
                .IsUnique();

            model.Entity<SentinelLiveMonitorDownstreamSystemEntity>()
                .HasIndex(d => d.Status);

            model.Entity<SentinelLiveMonitorDownstreamSystemEntity>()
                .HasIndex(d => d.IsActive);

            model.Entity<SentinelLiveMonitorDownstreamSystemEntity>()
                .HasIndex(d => new { d.Status, d.IsActive });

            // Sentinel Live Monitor Authority Chain Link configuration
            model.Entity<SentinelLiveMonitorAuthorityChainLinkEntity>()
                .HasKey(l => l.Id);

            model.Entity<SentinelLiveMonitorAuthorityChainLinkEntity>()
                .HasIndex(l => l.ChainId);

            model.Entity<SentinelLiveMonitorAuthorityChainLinkEntity>()
                .HasIndex(l => l.Authority);

            model.Entity<SentinelLiveMonitorAuthorityChainLinkEntity>()
                .HasIndex(l => l.IsValid);

            model.Entity<SentinelLiveMonitorAuthorityChainLinkEntity>()
                .HasIndex(l => new { l.ChainId, l.Position })
                .IsUnique();

            // Treasury Ops Contact Register configuration
            model.Entity<TreasuryOpsContactEntity>()
                .HasKey(c => c.ContactId);

            model.Entity<TreasuryOpsContactEntity>()
                .HasIndex(c => c.Country);

            model.Entity<TreasuryOpsContactEntity>()
                .HasIndex(c => c.InstitutionName);

            model.Entity<TreasuryOpsContactEntity>()
                .HasIndex(c => c.SwiftCode);

            model.Entity<TreasuryOpsContactEntity>()
                .HasIndex(c => c.Status);

            model.Entity<TreasuryOpsContactEntity>()
                .HasIndex(c => c.ContactType);

            model.Entity<TreasuryOpsContactEntity>()
                .HasIndex(c => c.OpsRiskFlag);

            model.Entity<TreasuryOpsContactEntity>()
                .HasIndex(c => new { c.Country, c.InstitutionName });

            model.Entity<TreasuryOpsContactEntity>()
                .HasIndex(c => new { c.Country, c.Status });

            // Treasury Ops Outreach Log configuration
            model.Entity<TreasuryOpsOutreachEntity>()
                .HasKey(o => o.OutreachId);

            model.Entity<TreasuryOpsOutreachEntity>()
                .HasIndex(o => o.ContactId);

            model.Entity<TreasuryOpsOutreachEntity>()
                .HasIndex(o => o.Country);

            model.Entity<TreasuryOpsOutreachEntity>()
                .HasIndex(o => o.InstitutionName);

            model.Entity<TreasuryOpsOutreachEntity>()
                .HasIndex(o => o.RequestType);

            model.Entity<TreasuryOpsOutreachEntity>()
                .HasIndex(o => o.Status);

            model.Entity<TreasuryOpsOutreachEntity>()
                .HasIndex(o => o.PriorityLevel);

            model.Entity<TreasuryOpsOutreachEntity>()
                .HasIndex(o => o.ResponseDeadline);

            model.Entity<TreasuryOpsOutreachEntity>()
                .HasIndex(o => o.SlaBreached);

            model.Entity<TreasuryOpsOutreachEntity>()
                .HasIndex(o => new { o.Country, o.Status });

            model.Entity<TreasuryOpsOutreachEntity>()
                .HasIndex(o => new { o.RequestType, o.Status });

            model.Entity<TreasuryOpsOutreachEntity>()
                .HasIndex(o => new { o.ContactId, o.CreatedAt });

            // BondRecord configuration
            model.Entity<BondRecord>()
                .HasKey(b => b.Id);

            model.Entity<BondRecord>()
                .HasIndex(b => b.BondId)
                .IsUnique();

            model.Entity<BondRecord>()
                .HasIndex(b => b.BondType);

            model.Entity<BondRecord>()
                .HasIndex(b => b.Beneficiary);

            model.Entity<BondRecord>()
                .HasIndex(b => b.Counterparty);

            model.Entity<BondRecord>()
                .HasIndex(b => b.Status);

            model.Entity<BondRecord>()
                .HasIndex(b => b.IsActive);

            model.Entity<BondRecord>()
                .HasIndex(b => b.VaultId);

            model.Entity<BondRecord>()
                .HasIndex(b => b.MaturityDate);

            model.Entity<BondRecord>()
                .HasIndex(b => new { b.Status, b.IsActive });

            model.Entity<BondRecord>()
                .HasIndex(b => new { b.Beneficiary, b.Status });

            model.Entity<BondRecord>()
                .Property(b => b.FaceValue)
                .HasPrecision(18, 2);

            model.Entity<BondRecord>()
                .Property(b => b.LloydsCoverageAmount)
                .HasPrecision(18, 2);

            model.Entity<BondRecord>()
                .Property(b => b.LloydsMaxValue)
                .HasPrecision(18, 2);

            model.Entity<BondRecord>()
                .Property(b => b.BinanceCurrentPrice)
                .HasPrecision(18, 8);

            model.Entity<BondRecord>()
                .Property(b => b.BinanceVolume24h)
                .HasPrecision(18, 2);

            // CryptoWalletRecord configuration
            model.Entity<CryptoWalletRecord>()
                .HasKey(w => w.Id);

            model.Entity<CryptoWalletRecord>()
                .HasIndex(w => w.WalletId)
                .IsUnique();

            model.Entity<CryptoWalletRecord>()
                .HasIndex(w => w.UserId);

            model.Entity<CryptoWalletRecord>()
                .HasIndex(w => w.VaultId);

            model.Entity<CryptoWalletRecord>()
                .HasIndex(w => w.Status);

            // CryptoTransactionRecord configuration
            model.Entity<CryptoTransactionRecord>()
                .HasKey(t => t.Id);

            model.Entity<CryptoTransactionRecord>()
                .HasIndex(t => t.TransactionId)
                .IsUnique();

            model.Entity<CryptoTransactionRecord>()
                .HasIndex(t => t.TxHash);

            model.Entity<CryptoTransactionRecord>()
                .HasIndex(t => t.WalletId);

            model.Entity<CryptoTransactionRecord>()
                .HasIndex(t => t.Status);

            model.Entity<CryptoTransactionRecord>()
                .HasIndex(t => t.CreatedAt);

            model.Entity<CryptoTransactionRecord>()
                .Property(t => t.Amount)
                .HasPrecision(28, 18);

            model.Entity<FabricCryptoRelayWithdrawalEntity>().HasKey(w => w.Id);
            model.Entity<FabricCryptoRelayWithdrawalEntity>().HasIndex(w => w.IdempotencyKey).IsUnique();
            model.Entity<FabricCryptoRelayWithdrawalEntity>().HasIndex(w => w.TxHash);
            model.Entity<FabricCryptoRelayWithdrawalEntity>().HasIndex(w => w.CreatedAt);
            model.Entity<FabricCryptoRelayWithdrawalEntity>().Property(w => w.Amount).HasPrecision(38, 18);

            model.Entity<CryptoTransactionRecord>()
                .Property(t => t.Fee)
                .HasPrecision(28, 18);

            // CryptoBalanceRecord configuration
            model.Entity<CryptoBalanceRecord>()
                .HasKey(b => b.Id);

            model.Entity<CryptoBalanceRecord>()
                .HasIndex(b => new { b.WalletId, b.Symbol })
                .IsUnique();

            model.Entity<CryptoBalanceRecord>()
                .Property(b => b.TotalBalance)
                .HasPrecision(28, 18);

            model.Entity<CryptoBalanceRecord>()
                .Property(b => b.AvailableBalance)
                .HasPrecision(28, 18);

            model.Entity<CryptoBalanceRecord>()
                .Property(b => b.PendingBalance)
                .HasPrecision(28, 18);

            model.Entity<CryptoBalanceRecord>()
                .Property(b => b.StakedBalance)
                .HasPrecision(28, 18);

            model.Entity<CryptoBalanceRecord>()
                .Property(b => b.UsdValue)
                .HasPrecision(18, 2);

            // CryptoDepositAddressRecord configuration
            model.Entity<CryptoDepositAddressRecord>()
                .HasKey(a => a.Id);

            model.Entity<CryptoDepositAddressRecord>()
                .HasIndex(a => a.WalletId);

            model.Entity<CryptoDepositAddressRecord>()
                .HasIndex(a => a.Address);

            model.Entity<CryptoDepositAddressRecord>()
                .HasIndex(a => new { a.WalletId, a.Network });

            // CryptoExchangeQuoteRecord configuration
            model.Entity<CryptoExchangeQuoteRecord>()
                .HasKey(q => q.Id);

            model.Entity<CryptoExchangeQuoteRecord>()
                .HasIndex(q => q.QuoteId)
                .IsUnique();

            model.Entity<CryptoExchangeQuoteRecord>()
                .HasIndex(q => q.Status);

            model.Entity<CryptoExchangeQuoteRecord>()
                .Property(q => q.FromAmount)
                .HasPrecision(28, 18);

            model.Entity<CryptoExchangeQuoteRecord>()
                .Property(q => q.ToAmount)
                .HasPrecision(28, 18);

            model.Entity<CryptoExchangeQuoteRecord>()
                .Property(q => q.ExchangeRate)
                .HasPrecision(28, 18);

            model.Entity<CryptoExchangeQuoteRecord>()
                .Property(q => q.Fee)
                .HasPrecision(28, 18);

            // CryptoStakingRecord configuration
            model.Entity<CryptoStakingRecord>()
                .HasKey(s => s.Id);

            model.Entity<CryptoStakingRecord>()
                .HasIndex(s => s.StakingId)
                .IsUnique();

            model.Entity<CryptoStakingRecord>()
                .HasIndex(s => s.WalletId);

            model.Entity<CryptoStakingRecord>()
                .HasIndex(s => s.Status);

            model.Entity<CryptoStakingRecord>()
                .Property(s => s.Amount)
                .HasPrecision(28, 18);

            model.Entity<CryptoStakingRecord>()
                .Property(s => s.Apy)
                .HasPrecision(10, 4);

            model.Entity<CryptoStakingRecord>()
                .Property(s => s.RewardsEarned)
                .HasPrecision(28, 18);

            // =====================================================
            // OPS CONTROL PLANE ENTITIES (Schema: ops)
            // Per KoreNet Ops Control Plane specification
            // =====================================================

            // TxnState configuration
            model.Entity<TxnStateEntity>(entity =>
            {
                entity.ToTable("txn_state", "ops");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.KoreId).IsUnique();
                entity.HasIndex(e => e.CorrelationId);
                entity.HasIndex(e => e.CurrentState);
                entity.HasIndex(e => e.TransactionId);
                entity.HasIndex(e => e.ProviderId);
                entity.HasIndex(e => e.BankCode);
                entity.HasIndex(e => e.Uetr);
                entity.HasIndex(e => e.BeneficiaryId);
                entity.HasIndex(e => e.SourceVaultId);
                entity.HasIndex(e => e.CaseId);
                entity.HasIndex(e => e.FreezeId);
                entity.HasIndex(e => e.SlaBreached);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => new { e.CurrentState, e.SlaBreached });
                entity.HasIndex(e => new { e.BankCode, e.CurrentState });
                entity.HasIndex(e => new { e.ProviderId, e.CurrentState });
                entity.Property(e => e.Amount).HasPrecision(18, 4);
                entity.Property(e => e.MetadataJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.RowVersion).IsRowVersion();
            });

            // TxnStateHistory configuration
            model.Entity<TxnStateHistoryEntity>(entity =>
            {
                entity.ToTable("txn_state_history", "ops");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.TxnStateId);
                entity.HasIndex(e => e.KoreId);
                entity.HasIndex(e => e.CorrelationId);
                entity.HasIndex(e => e.FromState);
                entity.HasIndex(e => e.ToState);
                entity.HasIndex(e => e.TriggerEventType);
                entity.HasIndex(e => e.TransitionAt);
                entity.HasIndex(e => e.IsValidTransition);
                entity.HasIndex(e => e.RuleId);
                entity.HasIndex(e => new { e.KoreId, e.TransitionAt });
                entity.HasIndex(e => new { e.TxnStateId, e.TransitionAt });
                entity.Property(e => e.SnapshotJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.MetadataJson).HasColumnType(jsonColumnType);
                entity.HasOne(e => e.TxnState)
                    .WithMany()
                    .HasForeignKey(e => e.TxnStateId)
                    .OnDelete(DeleteBehavior.Cascade);
            });

            // EventInbox configuration
            model.Entity<EventInboxEntity>(entity =>
            {
                entity.ToTable("event_inbox", "ops");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.EventId).IsUnique();
                entity.HasIndex(e => e.EventType);
                entity.HasIndex(e => e.KoreId);
                entity.HasIndex(e => e.CorrelationId);
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.ReceivedAt);
                entity.HasIndex(e => e.ProcessedAt);
                entity.HasIndex(e => e.DeadLettered);
                entity.HasIndex(e => e.NextRetryAt);
                entity.HasIndex(e => e.IdempotencyKey);
                entity.HasIndex(e => new { e.Status, e.NextRetryAt });
                entity.HasIndex(e => new { e.EventType, e.KoreId });
                entity.HasIndex(e => new { e.KoreId, e.ReceivedAt });
                entity.Property(e => e.PayloadJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.MetadataJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.RowVersion).IsRowVersion();
            });

            // EventDedupe configuration
            model.Entity<EventDedupeEntity>(entity =>
            {
                entity.ToTable("event_dedupe", "ops");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.EventId);
                entity.HasIndex(e => e.DedupeHash).IsUnique();
                // IngestEvent branches on IdempotencyKey, so uniqueness has to sit here too:
                // DedupeHash alone cannot separate two deliveries that share a key but differ in CorrelationId.
                entity.HasIndex(e => e.IdempotencyKey).IsUnique();
                entity.HasIndex(e => e.FirstSeenAt);
                entity.HasIndex(e => e.ExpiresAt);
                entity.HasIndex(e => new { e.EventType, e.KoreId, e.CorrelationId });
            });

            // BankProfile configuration
            model.Entity<BankProfileEntity>(entity =>
            {
                entity.ToTable("bank_profile", "ops");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.BankCode).IsUnique();
                entity.HasIndex(e => e.SwiftBic);
                entity.HasIndex(e => e.IsActive);
                entity.HasIndex(e => e.FeedType);
                entity.HasIndex(e => new { e.BankCode, e.IsActive });
                entity.Property(e => e.CorrelationOrderJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.ParsingRegexJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.EscalationMatrixJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.SupportedCurrenciesJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.NotificationChannelsJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.OperationsHoursJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.HolidayCalendarJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.MetadataJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.MaxTransactionAmount).HasPrecision(18, 4);
                entity.Property(e => e.DailyLimit).HasPrecision(18, 4);
                entity.Property(e => e.RowVersion).IsRowVersion();
            });

            // BankFeedCursor configuration
            model.Entity<BankFeedCursorEntity>(entity =>
            {
                entity.ToTable("bank_feed_cursor", "ops");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.BankProfileId);
                entity.HasIndex(e => e.BankCode);
                entity.HasIndex(e => e.AccountNumber);
                entity.HasIndex(e => e.LastPollAt);
                entity.HasIndex(e => e.IsPaused);
                entity.HasIndex(e => new { e.BankCode, e.AccountNumber }).IsUnique();
                entity.HasIndex(e => new { e.BankProfileId, e.AccountNumber });
                entity.Property(e => e.LastClosingBalance).HasPrecision(18, 4);
                entity.Property(e => e.CursorMetadataJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.RowVersion).IsRowVersion();
                entity.HasOne(e => e.BankProfile)
                    .WithMany()
                    .HasForeignKey(e => e.BankProfileId)
                    .OnDelete(DeleteBehavior.Restrict);
            });

            // SentinelRule configuration
            model.Entity<SentinelRuleEntity>(entity =>
            {
                entity.ToTable("sentinel_rule", "ops");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.RuleCode).IsUnique();
                entity.HasIndex(e => e.RuleCategory);
                entity.HasIndex(e => e.RuleType);
                entity.HasIndex(e => e.IsEnabled);
                entity.HasIndex(e => e.Priority);
                entity.HasIndex(e => e.EffectiveFrom);
                entity.HasIndex(e => e.EffectiveUntil);
                entity.HasIndex(e => new { e.IsEnabled, e.Priority });
                entity.HasIndex(e => new { e.RuleCategory, e.IsEnabled });
                entity.Property(e => e.TriggerEventTypesJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.ConditionParametersJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.ActionParametersJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.BankCodesJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.ProviderIdsJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.CurrenciesJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.ApprovalRolesJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.NotificationChannelsJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.MetadataJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.MinAmount).HasPrecision(18, 4);
                entity.Property(e => e.MaxAmount).HasPrecision(18, 4);
                entity.Property(e => e.RowVersion).IsRowVersion();
            });

            // SentinelRuleExecution configuration
            model.Entity<SentinelRuleExecutionEntity>(entity =>
            {
                entity.ToTable("sentinel_rule_execution", "ops");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.RuleId);
                entity.HasIndex(e => e.RuleCode);
                entity.HasIndex(e => e.KoreId);
                entity.HasIndex(e => e.CorrelationId);
                entity.HasIndex(e => e.TxnStateId);
                entity.HasIndex(e => e.TriggerEventId);
                entity.HasIndex(e => e.EvaluatedAt);
                entity.HasIndex(e => e.ConditionMet);
                entity.HasIndex(e => e.ActionExecuted);
                entity.HasIndex(e => e.CreatedCaseId);
                entity.HasIndex(e => e.CreatedFreezeId);
                entity.HasIndex(e => new { e.RuleId, e.EvaluatedAt });
                entity.HasIndex(e => new { e.KoreId, e.EvaluatedAt });
                entity.Property(e => e.ConditionEvaluationJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.ActionOutputJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.NotificationsSentJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.ExecutionContextJson).HasColumnType(jsonColumnType);
                entity.HasOne(e => e.Rule)
                    .WithMany()
                    .HasForeignKey(e => e.RuleId)
                    .OnDelete(DeleteBehavior.Restrict);
                entity.HasOne(e => e.TxnState)
                    .WithMany()
                    .HasForeignKey(e => e.TxnStateId)
                    .OnDelete(DeleteBehavior.SetNull);
            });

            // KoreCRM store configuration
            model.Entity<CrmContactEntity>(entity =>
            {
                entity.HasIndex(e => e.Email);
                entity.HasIndex(e => e.TenantId);
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.PrimaryBic);
                entity.HasIndex(e => e.CreatedAtUtc);
            });
            model.Entity<CrmInteractionEntity>(entity =>
            {
                entity.HasIndex(e => e.ContactId);
                entity.HasIndex(e => new { e.ContactId, e.InteractionType });
                entity.HasIndex(e => e.CreatedAtUtc);
            });
            model.Entity<CrmNoteEntity>(entity =>
            {
                entity.HasIndex(e => e.ContactId);
            });
            model.Entity<CrmRelationshipEntity>(entity =>
            {
                entity.HasIndex(e => e.SourceContactId);
                entity.HasIndex(e => e.TargetContactId);
            });
            model.Entity<CrmBeneficiaryLinkEntity>(entity =>
            {
                entity.HasIndex(e => new { e.ContactId, e.BeneficiaryId }).IsUnique();
                entity.HasIndex(e => e.BeneficiaryId);
            });
            model.Entity<CrmDlqEntryEntity>(entity =>
            {
                entity.HasIndex(e => e.ContactId);
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.CreatedAtUtc);
            });
            model.Entity<CrmApprovalEntity>(entity =>
            {
                entity.HasIndex(e => e.ContactId);
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.CreatedAtUtc);
            });
            model.Entity<CrmAuditEntryEntity>(entity =>
            {
                entity.HasIndex(e => new { e.EntityType, e.EntityId });
                entity.HasIndex(e => e.OccurredAtUtc);
            });

            // Q.U.E.S.T. attestation projection — one row per (candidate, scenario)
            model.Entity<QuestTrainingAttestationEntity>(entity =>
            {
                entity.HasKey(e => new { e.CandidateOperatorId, e.ScenarioId });
                entity.HasIndex(e => e.ValidUntilUtc);
                entity.HasIndex(e => e.ShadowCampaignId);
            });

            // KMA store configuration
            model.Entity<KmaAddressEntity>(entity =>
            {
                entity.HasIndex(e => e.Username).IsUnique();
                entity.HasIndex(e => e.KoreId);
            });
            model.Entity<KmaUserBalanceEntity>(entity =>
            {
                entity.HasKey(e => new { e.KoreId, e.Currency });
            });
            model.Entity<KmaLinkedAccountEntity>(entity =>
            {
                entity.HasIndex(e => e.KoreId);
                // EnsureUserInitialized creates exactly one wallet + vault pair
                // per user; partial unique index makes that idempotent across replicas.
                entity.HasIndex(e => new { e.KoreId, e.AccountType })
                    .IsUnique()
                    .HasFilter("[AccountType] IN ('koresafe_wallet', 'koresafe_vault')");
            });
            model.Entity<KmaRecentActivityEntity>(entity =>
            {
                entity.HasIndex(e => new { e.KoreId, e.TimestampUtc });
            });
            model.Entity<KmaHoldingVaultEntity>(entity =>
            {
                entity.HasIndex(e => new { e.KoreId, e.Status });
            });
            model.Entity<KmaPullAggregateEntity>(entity =>
            {
                entity.HasKey(e => new { e.SourceType, e.SourceId, e.Currency });
            });

            // QGM identity registry configuration
            model.Entity<QgmKoreIdFacetEntity>(entity =>
            {
                entity.HasIndex(e => e.KoreId);
                // One live (type, value) -> one KoreID; revoked rows release the
                // binding so the identifier may be re-issued.
                entity.HasIndex(e => new { e.FacetType, e.FacetValue })
                    .IsUnique()
                    .HasFilter("[Revoked] = 0");
            });
            model.Entity<QgmKoreIdAliasEntity>(entity =>
            {
                entity.HasIndex(e => new { e.CanonicalKoreId, e.Scope }).IsUnique();
            });

            // Sovereign governance configuration
            model.Entity<SovereignArticleEntity>(entity =>
            {
                entity.HasIndex(e => e.ArticleType);
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.SequenceNumber);
            });
            model.Entity<SovereignAmendmentEntity>(entity =>
            {
                entity.HasIndex(e => e.TargetArticleId);
                entity.HasIndex(e => e.Outcome);
            });
            model.Entity<SovereignAmendmentVoteEntity>(entity =>
            {
                // One vote per voter per proposal — race-safe dedup
                entity.HasKey(e => new { e.ProposalId, e.VoterId });
            });
            model.Entity<SovereignExemptionEntity>(entity =>
            {
                entity.HasIndex(e => e.EntityIdentifier);
                entity.HasIndex(e => e.Category);
                entity.HasIndex(e => e.IsActive);
            });
            model.Entity<SovereignCanonBlockEntity>(entity =>
            {
                entity.HasIndex(e => e.BlockedAtUtc);
            });
            model.Entity<SovereignAuditResultEntity>(entity =>
            {
                entity.HasIndex(e => e.StartTimeUtc);
            });

            // Territorial configuration
            model.Entity<TerritorialPathwayEntity>(entity =>
            {
                entity.HasIndex(e => e.PathwayType);
                entity.HasIndex(e => e.TargetJurisdiction);
            });
            model.Entity<TerritorialConflictRuleEntity>(entity =>
            {
                entity.HasIndex(e => e.PrimaryJurisdiction);
                entity.HasIndex(e => e.SecondaryJurisdiction);
            });
            model.Entity<TerritorialTreatyTemplateEntity>(entity =>
            {
                entity.HasIndex(e => e.TreatyType);
            });
            model.Entity<TerritorialRecognitionMilestoneEntity>(entity =>
            {
                entity.HasIndex(e => e.PlanId);
                entity.HasIndex(e => e.Phase);
                entity.HasIndex(e => e.Status);
            });

            // TreasuryGrant configuration
            model.Entity<TreasuryGrantEntity>(entity =>
            {
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.Segment);
                entity.HasIndex(e => e.ApplicantId);
            });
            model.Entity<TreasuryGrantMilestoneEntity>(entity =>
            {
                entity.HasIndex(e => e.GrantId);
            });
            model.Entity<TreasuryGrantDisbursementEntity>(entity =>
            {
                entity.HasIndex(e => e.GrantId);
            });
            model.Entity<TreasuryAllocationBudgetEntity>(entity =>
            {
                entity.HasIndex(e => e.FiscalPeriod);
            });
            model.Entity<TreasuryAllocationLineEntity>(entity =>
            {
                entity.HasKey(e => new { e.BudgetId, e.Segment });
            });
            model.Entity<TreasuryCostOfCapitalEntity>(entity =>
            {
                entity.HasIndex(e => e.Method);
                entity.HasIndex(e => e.CalculatedAtUtc);
            });

            // Recognition configuration
            model.Entity<RecognitionLedgerMappingEntity>(entity =>
            {
                entity.HasIndex(e => e.VaultId);
                entity.HasIndex(e => e.BankAccountId);
                entity.HasIndex(e => e.GeneralLedgerCode);
                entity.HasIndex(e => e.MappingStatus);
            });
            model.Entity<RecognitionOpsInstructionEntity>(entity =>
            {
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.EpochId);
            });
            model.Entity<RecognitionMtNarrativeEntity>(entity =>
            {
                entity.HasIndex(e => e.TransactionReference);
                entity.HasIndex(e => e.MessageType);
            });

            // IFICH configuration
            model.Entity<IfichStateEntryEntity>(entity =>
            {
                entity.HasKey(e => new { e.StoreName, e.EntryKey });
            });
            model.Entity<IfichStateIndexEntity>(entity =>
            {
                entity.HasKey(e => new { e.StoreName, e.IndexName, e.IndexValue, e.EntryKey });
                entity.HasIndex(e => new { e.StoreName, e.IndexName, e.IndexValue });
            });

            model.Entity<LiquiditySourceRegistryEntity>(entity =>
            {
                entity.HasKey(e => new { e.Source, e.LookupKey });
            });

            // ApprovalRequest configuration
            model.Entity<ApprovalRequestEntity>(entity =>
            {
                entity.ToTable("approval_request", "ops");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.ApprovalRequestId).IsUnique();
                entity.HasIndex(e => e.KoreId);
                entity.HasIndex(e => e.CorrelationId);
                entity.HasIndex(e => e.TransactionId);
                entity.HasIndex(e => e.CaseId);
                entity.HasIndex(e => e.FreezeId);
                entity.HasIndex(e => e.ApprovalType);
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.RequestedAt);
                entity.HasIndex(e => e.ExpiresAt);
                entity.HasIndex(e => e.Priority);
                entity.HasIndex(e => e.RequestedByUserId);
                entity.HasIndex(e => new { e.Status, e.ExpiresAt });
                entity.HasIndex(e => new { e.ApprovalType, e.Status });
                entity.Property(e => e.ApprovalChainJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.ContextJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.SupportingDocumentsJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.ResubmitRequirementsJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.ConditionsJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.MetadataJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.Amount).HasPrecision(18, 4);
                entity.Property(e => e.RowVersion).IsRowVersion();
            });

            // ApprovalStep configuration
            model.Entity<ApprovalStepEntity>(entity =>
            {
                entity.ToTable("approval_step", "ops");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.ApprovalRequestId);
                entity.HasIndex(e => e.RequiredRole);
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.ApproverUserId);
                entity.HasIndex(e => e.ProcessedAt);
                entity.HasIndex(e => new { e.ApprovalRequestId, e.StepNumber }).IsUnique();
                entity.HasIndex(e => new { e.RequiredRole, e.Status });
                entity.Property(e => e.MetadataJson).HasColumnType(jsonColumnType);
                entity.HasOne(e => e.ApprovalRequest)
                    .WithMany()
                    .HasForeignKey(e => e.ApprovalRequestId)
                    .OnDelete(DeleteBehavior.Cascade);
            });

            // ApprovalAuditHash configuration
            model.Entity<ApprovalAuditHashEntity>(entity =>
            {
                entity.ToTable("approval_audit_hash", "ops");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.ApprovalRequestId);
                entity.HasIndex(e => e.ApprovalStepId);
                entity.HasIndex(e => e.ChainHash);
                entity.HasIndex(e => e.ActionTimestamp);
                entity.HasIndex(e => e.BlockchainAnchorTx);
                entity.HasIndex(e => new { e.ApprovalRequestId, e.SequenceNumber }).IsUnique();
                entity.Property(e => e.DataSnapshotJson).HasColumnType(jsonColumnType);
                entity.HasOne(e => e.ApprovalRequest)
                    .WithMany()
                    .HasForeignKey(e => e.ApprovalRequestId)
                    .OnDelete(DeleteBehavior.Cascade);
                entity.HasOne(e => e.ApprovalStep)
                    .WithMany()
                    .HasForeignKey(e => e.ApprovalStepId)
                    .OnDelete(DeleteBehavior.SetNull);
            });

            // EvidencePack configuration
            model.Entity<EvidencePackEntity>(entity =>
            {
                entity.ToTable("evidence_pack", "ops");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.EvidencePackId).IsUnique();
                entity.HasIndex(e => e.KoreId);
                entity.HasIndex(e => e.CorrelationId);
                entity.HasIndex(e => e.TransactionId);
                entity.HasIndex(e => e.CaseId);
                entity.HasIndex(e => e.FreezeId);
                entity.HasIndex(e => e.MismatchId);
                entity.HasIndex(e => e.PackType);
                entity.HasIndex(e => e.PackHash);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => e.LegalHold);
                entity.HasIndex(e => e.ExpiresAt);
                entity.HasIndex(e => e.BlockchainAnchorTx);
                entity.HasIndex(e => new { e.PackType, e.CreatedAt });
                entity.Property(e => e.ContentsManifestJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.AuthorizedUsersJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.AccessLogJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.MetadataJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.RowVersion).IsRowVersion();
            });

            // NotificationOutbox configuration
            model.Entity<NotificationOutboxEntity>(entity =>
            {
                entity.ToTable("notification_outbox", "ops");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.NotificationId).IsUnique();
                entity.HasIndex(e => e.KoreId);
                entity.HasIndex(e => e.CorrelationId);
                entity.HasIndex(e => e.CaseId);
                entity.HasIndex(e => e.ApprovalRequestId);
                entity.HasIndex(e => e.NotificationType);
                entity.HasIndex(e => e.Channel);
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.Priority);
                entity.HasIndex(e => e.ScheduledAt);
                entity.HasIndex(e => e.SentAt);
                entity.HasIndex(e => e.NextRetryAt);
                entity.HasIndex(e => new { e.Status, e.ScheduledAt });
                entity.HasIndex(e => new { e.Status, e.NextRetryAt });
                entity.HasIndex(e => new { e.Channel, e.Status });
                entity.Property(e => e.TemplateDataJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.ExternalResponseJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.AttachmentsJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.MetadataJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.RowVersion).IsRowVersion();
            });

            // EscalationRecord configuration
            model.Entity<EscalationRecordEntity>(entity =>
            {
                entity.ToTable("escalation_record", "ops");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.EscalationId).IsUnique();
                entity.HasIndex(e => e.KoreId);
                entity.HasIndex(e => e.CorrelationId);
                entity.HasIndex(e => e.TxnStateId);
                entity.HasIndex(e => e.CaseId);
                entity.HasIndex(e => e.EscalationType);
                entity.HasIndex(e => e.EscalationCategory);
                entity.HasIndex(e => e.EscalatedAt);
                entity.HasIndex(e => e.NewLevel);
                entity.HasIndex(e => e.Resolved);
                entity.HasIndex(e => e.SlaBreached);
                entity.HasIndex(e => e.BankCode);
                entity.HasIndex(e => e.ProviderId);
                entity.HasIndex(e => new { e.EscalationType, e.EscalatedAt });
                entity.HasIndex(e => new { e.Resolved, e.EscalatedAt });
                entity.HasIndex(e => new { e.NewLevel, e.Resolved });
                entity.Property(e => e.NotificationsSentJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.ActionsTakenJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.ContextSnapshotJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.MetadataJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.Amount).HasPrecision(18, 4);
                entity.HasOne(e => e.TxnState)
                    .WithMany()
                    .HasForeignKey(e => e.TxnStateId)
                    .OnDelete(DeleteBehavior.SetNull);
            });

            // Post-Settlement Control: Payment entity configuration
            model.Entity<PaymentEntity>(entity =>
            {
                entity.ToTable("payment", "settlement");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.KoreId).IsUnique();
                entity.HasIndex(e => e.UETR);
                entity.HasIndex(e => e.FedwireRef);
                entity.HasIndex(e => e.CurrentState);
                entity.HasIndex(e => e.IsFrozen);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => e.CorrelationId);
                entity.HasIndex(e => new { e.CurrentState, e.IsFrozen });
                entity.HasIndex(e => new { e.Rail, e.CurrentState });
                entity.Property(e => e.Amount).HasPrecision(20, 2);
                entity.Property(e => e.MetadataJson).HasColumnType(jsonColumnType);
            });

            // Post-Settlement Control: SettlementConfirmation entity configuration
            model.Entity<SettlementConfirmationEntity>(entity =>
            {
                entity.ToTable("settlement_confirmation", "settlement");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.PaymentId);
                entity.HasIndex(e => e.ClearingRef);
                entity.HasIndex(e => e.ConfirmedAt);
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => new { e.PaymentId, e.Status });
                entity.Property(e => e.SettlementAmount).HasPrecision(20, 2);
                entity.Property(e => e.ExchangeRate).HasPrecision(18, 8);
                entity.Property(e => e.Fees).HasPrecision(18, 2);
                entity.Property(e => e.MetadataJson).HasColumnType(jsonColumnType);
                entity.HasOne(e => e.Payment)
                    .WithMany()
                    .HasForeignKey(e => e.PaymentId)
                    .OnDelete(DeleteBehavior.Cascade);
            });

            // Post-Settlement Control: BankAck entity configuration
            model.Entity<BankAckEntity>(entity =>
            {
                entity.ToTable("bank_ack", "settlement");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => new { e.PaymentId, e.BankRole });
                entity.HasIndex(e => e.AckRef);
                entity.HasIndex(e => e.AckAt);
                entity.HasIndex(e => e.AckStatus);
                entity.HasIndex(e => new { e.PaymentId, e.AckStatus });
                entity.Property(e => e.MetadataJson).HasColumnType(jsonColumnType);
                entity.HasOne(e => e.Payment)
                    .WithMany()
                    .HasForeignKey(e => e.PaymentId)
                    .OnDelete(DeleteBehavior.Cascade);
            });

            // Post-Settlement Control: PostingVisibility entity configuration
            model.Entity<PostingVisibilityEntity>(entity =>
            {
                entity.ToTable("posting_visibility", "settlement");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.PaymentId);
                entity.HasIndex(e => e.IsCustomerVisible);
                entity.HasIndex(e => e.LastCheckedAt);
                entity.HasIndex(e => new { e.PaymentId, e.IsCustomerVisible });
                entity.Property(e => e.MetadataJson).HasColumnType(jsonColumnType);
                entity.HasOne(e => e.Payment)
                    .WithMany()
                    .HasForeignKey(e => e.PaymentId)
                    .OnDelete(DeleteBehavior.Cascade);
            });

            // Post-Settlement Control: PaymentStateTransition entity configuration (immutable audit)
            model.Entity<PaymentStateTransitionEntity>(entity =>
            {
                entity.ToTable("payment_state_transition", "settlement");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.PaymentId);
                entity.HasIndex(e => e.At);
                entity.HasIndex(e => e.CorrelationId);
                entity.HasIndex(e => e.ToState);
                entity.HasIndex(e => new { e.PaymentId, e.At });
                entity.HasIndex(e => new { e.FromState, e.ToState });
                entity.Property(e => e.EvidenceRefs).HasColumnType(jsonColumnType);
                entity.Property(e => e.MetadataJson).HasColumnType(jsonColumnType);
                entity.HasOne(e => e.Payment)
                    .WithMany()
                    .HasForeignKey(e => e.PaymentId)
                    .OnDelete(DeleteBehavior.Cascade);
            });

            // Post-Settlement Control: PostSettlementTrigger entity configuration
            model.Entity<PostSettlementTriggerEntity>(entity =>
            {
                entity.ToTable("post_settlement_trigger", "settlement");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.PaymentId);
                entity.HasIndex(e => e.TriggerType);
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.ArmedAt);
                entity.HasIndex(e => e.FiredAt);
                entity.HasIndex(e => e.SlaDeadline);
                entity.HasIndex(e => new { e.Status, e.TriggerType });
                entity.HasIndex(e => new { e.PaymentId, e.Status });
                entity.Property(e => e.Payload).HasColumnType(jsonColumnType);
                entity.Property(e => e.MetadataJson).HasColumnType(jsonColumnType);
                entity.HasOne(e => e.Payment)
                    .WithMany()
                    .HasForeignKey(e => e.PaymentId)
                    .OnDelete(DeleteBehavior.SetNull);
            });

            // Post-Settlement Control: PostSettlementEscalation entity configuration
            model.Entity<PostSettlementEscalationEntity>(entity =>
            {
                entity.ToTable("post_settlement_escalation", "settlement");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.PaymentId);
                entity.HasIndex(e => e.Level);
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => e.TriggerId);
                entity.HasIndex(e => new { e.PaymentId, e.Status });
                entity.HasIndex(e => new { e.Level, e.Status });
                entity.Property(e => e.MetadataJson).HasColumnType(jsonColumnType);
                entity.HasOne(e => e.Payment)
                    .WithMany()
                    .HasForeignKey(e => e.PaymentId)
                    .OnDelete(DeleteBehavior.Cascade);
                entity.HasOne(e => e.Trigger)
                    .WithMany()
                    .HasForeignKey(e => e.TriggerId)
                    .OnDelete(DeleteBehavior.SetNull);
            });

            // Post-Settlement Control: PaymentStatusView entity configuration (dashboard read model)
            model.Entity<PaymentStatusViewEntity>(entity =>
            {
                entity.ToTable("payment_status_view", "settlement");
                entity.HasKey(e => e.PaymentId);
                entity.HasIndex(e => e.KoreId).IsUnique();
                entity.HasIndex(e => e.CurrentState);
                entity.HasIndex(e => e.VisibilityState);
                entity.HasIndex(e => e.IsFrozen);
                entity.HasIndex(e => e.SlaDeadline);
                entity.HasIndex(e => e.EscalationLevel);
                entity.HasIndex(e => e.LastEvidenceAt);
                entity.HasIndex(e => new { e.CurrentState, e.IsFrozen });
                entity.HasIndex(e => new { e.SlaBreached, e.SlaDeadline });
                entity.Property(e => e.Amount).HasPrecision(20, 2);
            });

            // =====================================================
            // DASHBOARD ENTITIES (Schema: dashboard)
            // Per Dashboard schema specification v1.0
            // =====================================================

            // TransactionCase entity configuration
            model.Entity<TransactionCaseEntity>(entity =>
            {
                entity.ToTable("transaction_case", "dashboard");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.KoreId).IsUnique();
                entity.HasIndex(e => e.CorrelationId);
                entity.HasIndex(e => e.Uetr);
                entity.HasIndex(e => e.Bank);
                entity.HasIndex(e => e.Channel);
                entity.HasIndex(e => e.Currency);
                entity.HasIndex(e => e.ValueDate);
                entity.HasIndex(e => e.PostedAt);
                entity.HasIndex(e => e.AckStatus);
                entity.HasIndex(e => e.Tier);
                entity.HasIndex(e => e.TierEnteredAt);
                entity.HasIndex(e => e.SlaDeadlineAt);
                entity.HasIndex(e => e.Materiality);
                entity.HasIndex(e => e.Owner);
                entity.HasIndex(e => e.LastContactAt);
                entity.HasIndex(e => e.LastResponseClassification);
                entity.HasIndex(e => e.CreatedAt);
                // Composite indexes for common query patterns
                entity.HasIndex(e => new { e.Tier, e.Materiality });
                entity.HasIndex(e => new { e.Tier, e.AckStatus });
                entity.HasIndex(e => new { e.Bank, e.Tier });
                entity.HasIndex(e => new { e.Materiality, e.AckStatus });
                entity.HasIndex(e => new { e.SlaDeadlineAt, e.Tier });
                // Property configurations
                entity.Property(e => e.Amount).HasPrecision(18, 4);
                entity.Property(e => e.AckTypesSeen).HasColumnType(textArrayColumnType);
                entity.Property(e => e.RiskFlags).HasColumnType(textArrayColumnType);
                entity.Property(e => e.EvidencePackUris).HasColumnType(textArrayColumnType);
                entity.Property(e => e.MetadataJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.RowVersion).IsRowVersion();
            });

            // EscalationEvent entity configuration
            model.Entity<EscalationEventEntity>(entity =>
            {
                entity.ToTable("escalation_event", "dashboard");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.EventId).IsUnique();
                entity.HasIndex(e => e.KoreId);
                entity.HasIndex(e => e.Timestamp);
                entity.HasIndex(e => e.Tier);
                entity.HasIndex(e => e.Action);
                entity.HasIndex(e => e.Outcome);
                entity.HasIndex(e => e.CreatedAt);
                // Composite indexes for common query patterns
                entity.HasIndex(e => new { e.KoreId, e.Timestamp });
                entity.HasIndex(e => new { e.Tier, e.Timestamp });
                entity.HasIndex(e => new { e.Action, e.Outcome });
                // Property configurations
                entity.Property(e => e.MetadataJson).HasColumnType(jsonColumnType);
                // Configure relationship to TransactionCase using KoreId as the principal key
                entity.HasOne(e => e.TransactionCase)
                    .WithMany()
                    .HasForeignKey(e => e.KoreId)
                    .HasPrincipalKey(t => t.KoreId)
                    .OnDelete(DeleteBehavior.Restrict);
            });

            // ============================================================================
            // KoreOne Global Black Mastercard World Elite Card Issuance Entity Configurations
            // ============================================================================

            // CardStockBatch entity configuration
            model.Entity<CardStockBatchEntity>(entity =>
            {
                entity.ToTable("card_stock_batches", "card_issuance");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.BatchRef).IsUnique();
                entity.HasIndex(e => e.Scheme);
                entity.HasIndex(e => e.ProductTier);
                entity.HasIndex(e => e.ProgramCode);
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.Supplier);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => new { e.Scheme, e.ProductTier, e.Status });
                entity.HasIndex(e => new { e.ProgramCode, e.Status });
                entity.HasMany(e => e.Items)
                    .WithOne(i => i.Batch)
                    .HasForeignKey(i => i.BatchId)
                    .OnDelete(DeleteBehavior.Restrict);
            });

            // CardStockItem entity configuration
            model.Entity<CardStockItemEntity>(entity =>
            {
                entity.ToTable("card_stock_items", "card_issuance");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.BatchId);
                entity.HasIndex(e => e.PhysicalSerialRef);
                entity.HasIndex(e => e.ChipUid);
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.ReservedForTenantId);
                entity.HasIndex(e => e.IssuedCardId);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => new { e.BatchId, e.Status });
                entity.HasIndex(e => new { e.Status, e.ReservedForTenantId });
            });

            // IssuedCard entity configuration
            model.Entity<IssuedCardEntity>(entity =>
            {
                entity.ToTable("issued_cards", "card_issuance");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.ExternalCardId).IsUnique();
                entity.HasIndex(e => e.ProgramCode);
                entity.HasIndex(e => e.ProcessorCardRef);
                entity.HasIndex(e => e.MaskedPan);
                entity.HasIndex(e => e.Scheme);
                entity.HasIndex(e => e.ProductTier);
                entity.HasIndex(e => e.CardType);
                entity.HasIndex(e => e.LifecycleStatus);
                entity.HasIndex(e => e.ActivationStatus);
                entity.HasIndex(e => e.MirrorGroupId);
                entity.HasIndex(e => e.CardholderKoreId);
                entity.HasIndex(e => e.CardStockItemId);
                entity.HasIndex(e => e.LimitsProfileId);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => e.ActivatedAt);
                entity.HasIndex(e => new { e.ProgramCode, e.LifecycleStatus });
                entity.HasIndex(e => new { e.Scheme, e.ProductTier, e.LifecycleStatus });
                entity.HasIndex(e => new { e.CardholderKoreId, e.LifecycleStatus });
                entity.HasIndex(e => new { e.LifecycleStatus, e.ActivationStatus });
                entity.HasMany(e => e.VirtualMirrors)
                    .WithOne(m => m.IssuedCard)
                    .HasForeignKey(m => m.IssuedCardId)
                    .OnDelete(DeleteBehavior.Restrict);
                entity.HasMany(e => e.VaultBindings)
                    .WithOne(b => b.IssuedCard)
                    .HasForeignKey(b => b.IssuedCardId)
                    .OnDelete(DeleteBehavior.Restrict);
                entity.HasMany(e => e.AuditEvents)
                    .WithOne(a => a.IssuedCard)
                    .HasForeignKey(a => a.IssuedCardId)
                    .OnDelete(DeleteBehavior.Restrict);
            });

            // VirtualCardMirror entity configuration
            model.Entity<VirtualCardMirrorEntity>(entity =>
            {
                entity.ToTable("virtual_card_mirrors", "card_issuance");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.MirrorGroupId);
                entity.HasIndex(e => e.IssuedCardId);
                entity.HasIndex(e => e.VirtualTokenRef);
                entity.HasIndex(e => e.WalletProvisioningState);
                entity.HasIndex(e => e.MirrorState);
                entity.HasIndex(e => e.TokenStatus);
                entity.HasIndex(e => e.WalletProvider);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => new { e.MirrorGroupId, e.MirrorState });
                entity.HasIndex(e => new { e.IssuedCardId, e.TokenStatus });
                entity.HasIndex(e => new { e.WalletProvider, e.WalletProvisioningState });
            });

            // VaultInstrumentBinding entity configuration
            model.Entity<VaultInstrumentBindingEntity>(entity =>
            {
                entity.ToTable("vault_instrument_bindings", "card_issuance");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.VaultId);
                entity.HasIndex(e => e.InstrumentType);
                entity.HasIndex(e => e.IssuedCardId);
                entity.HasIndex(e => e.BindingState);
                entity.HasIndex(e => e.SpendingState);
                entity.HasIndex(e => e.LimitsProfileId);
                entity.HasIndex(e => e.KoreId);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => e.ActivatedAt);
                entity.HasIndex(e => new { e.VaultId, e.BindingState });
                entity.HasIndex(e => new { e.IssuedCardId, e.BindingState });
                entity.HasIndex(e => new { e.VaultId, e.IssuedCardId }).IsUnique();
                entity.HasIndex(e => new { e.BindingState, e.SpendingState });
                entity.Property(e => e.AutoTopupThreshold).HasPrecision(18, 2);
                entity.Property(e => e.AutoTopupAmount).HasPrecision(18, 2);
            });

            // LimitsProfile entity configuration
            model.Entity<LimitsProfileEntity>(entity =>
            {
                entity.ToTable("limits_profiles", "card_issuance");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.ProfileName);
                entity.HasIndex(e => e.ProgramCode);
                entity.HasIndex(e => e.IsDefault);
                entity.HasIndex(e => e.IsActive);
                entity.HasIndex(e => e.Currency);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => new { e.ProgramCode, e.IsDefault });
                entity.HasIndex(e => new { e.ProgramCode, e.IsActive });
                entity.Property(e => e.DailyLimit).HasPrecision(18, 2);
                entity.Property(e => e.PerTransactionLimit).HasPrecision(18, 2);
                entity.Property(e => e.WeeklyLimit).HasPrecision(18, 2);
                entity.Property(e => e.MonthlyLimit).HasPrecision(18, 2);
                entity.Property(e => e.AnnualLimit).HasPrecision(18, 2);
                entity.Property(e => e.AtmDailyLimit).HasPrecision(18, 2);
                entity.Property(e => e.AtmPerTransactionLimit).HasPrecision(18, 2);
                entity.Property(e => e.AtmWeeklyLimit).HasPrecision(18, 2);
                entity.Property(e => e.OnlineDailyLimit).HasPrecision(18, 2);
                entity.Property(e => e.ContactlessPerTransactionLimit).HasPrecision(18, 2);
                entity.Property(e => e.ContactlessDailyLimit).HasPrecision(18, 2);
                entity.Property(e => e.InternationalDailyLimit).HasPrecision(18, 2);
                entity.Property(e => e.MccAllowlistJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.MccBlocklistJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.MerchantAllowlistJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.MerchantBlocklistJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.GeoRulesJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.VelocityRulesJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.TimeBasedRulesJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.RiskRulesJson).HasColumnType(jsonColumnType);
            });

            // CardIssuanceAuditEvent entity configuration (IMMUTABLE)
            model.Entity<CardIssuanceAuditEventEntity>(entity =>
            {
                entity.ToTable("card_issuance_audit_events", "card_issuance");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.EventId).IsUnique();
                entity.HasIndex(e => e.EventType);
                entity.HasIndex(e => e.SubjectType);
                entity.HasIndex(e => e.SubjectId);
                entity.HasIndex(e => e.CorrelationId);
                entity.HasIndex(e => e.ActorId);
                entity.HasIndex(e => e.ProgramCode);
                entity.HasIndex(e => e.VaultId);
                entity.HasIndex(e => e.IssuedCardId);
                entity.HasIndex(e => e.IdempotencyKey);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => new { e.EventType, e.CreatedAt });
                entity.HasIndex(e => new { e.SubjectType, e.SubjectId });
                entity.HasIndex(e => new { e.SubjectType, e.SubjectId, e.CreatedAt });
                entity.HasIndex(e => new { e.ProgramCode, e.EventType });
                entity.HasIndex(e => new { e.VaultId, e.EventType });
                entity.HasIndex(e => new { e.IssuedCardId, e.EventType });
                entity.Property(e => e.PayloadJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.PreviousStateJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.NewStateJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.RiskFactorsJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.ComplianceFlagsJson).HasColumnType(jsonColumnType);
            });

            // Settlement Authority Event entity configuration
            model.Entity<SettlementAuthorityEventEntity>(entity =>
            {
                entity.ToTable("settlement_authority_events", "settlement_authority");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.EventId).IsUnique();
                entity.HasIndex(e => e.KoreId);
                entity.HasIndex(e => e.UETR);
                entity.HasIndex(e => e.TRN);
                entity.HasIndex(e => e.IMAD);
                entity.HasIndex(e => e.OMAD);
                entity.HasIndex(e => e.EventType);
                entity.HasIndex(e => e.MessageType);
                entity.HasIndex(e => e.Rail);
                entity.HasIndex(e => e.SourceBank);
                entity.HasIndex(e => e.TargetBank);
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.PostingStatus);
                entity.HasIndex(e => e.BankAckReceived);
                entity.HasIndex(e => e.InternallyPosted);
                entity.HasIndex(e => e.SlaStatus);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => new { e.KoreId, e.EventType });
                entity.HasIndex(e => new { e.SourceBank, e.Status });
                entity.HasIndex(e => new { e.BankAckReceived, e.InternallyPosted });
                entity.HasIndex(e => new { e.Rail, e.MessageType });
                entity.Property(e => e.Amount).HasPrecision(38, 2);
            });

            // Settlement Authority Bank ACK entity configuration
            model.Entity<SettlementAuthorityBankAckEntity>(entity =>
            {
                entity.ToTable("settlement_authority_bank_acks", "settlement_authority");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.AckId).IsUnique();
                entity.HasIndex(e => e.EventId);
                entity.HasIndex(e => e.KoreId);
                entity.HasIndex(e => e.UETR);
                entity.HasIndex(e => e.AckType);
                entity.HasIndex(e => e.BankName);
                entity.HasIndex(e => e.AckStatus);
                entity.HasIndex(e => e.Rail);
                entity.HasIndex(e => e.MessageType);
                entity.HasIndex(e => e.AckReceivedAt);
                entity.HasIndex(e => e.IsPositiveAck);
                entity.HasIndex(e => e.IsSettlementFinal);
                entity.HasIndex(e => e.TriggersDeterministicPosting);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => new { e.EventId, e.AckType });
                entity.HasIndex(e => new { e.BankName, e.AckStatus });
                entity.HasIndex(e => new { e.IsPositiveAck, e.IsSettlementFinal });
                entity.Property(e => e.Amount).HasPrecision(38, 2);
            });

            // Settlement Authority Ledger Exposure entity configuration
            model.Entity<SettlementAuthorityLedgerExposureEntity>(entity =>
            {
                entity.ToTable("settlement_authority_ledger_exposures", "settlement_authority");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.ExposureId).IsUnique();
                entity.HasIndex(e => e.EventId);
                entity.HasIndex(e => e.KoreId);
                entity.HasIndex(e => e.UETR);
                entity.HasIndex(e => e.BankName);
                entity.HasIndex(e => e.InferredLedgerName);
                entity.HasIndex(e => e.TrapState);
                entity.HasIndex(e => e.HoldClassification);
                entity.HasIndex(e => e.SlaBreachTimestamp);
                entity.HasIndex(e => e.IsExposureActive);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => new { e.BankName, e.TrapState });
                entity.HasIndex(e => new { e.IsExposureActive, e.TrapState });
                entity.HasIndex(e => new { e.KoreId, e.IsExposureActive });
                entity.Property(e => e.Amount).HasPrecision(38, 2);
                entity.Property(e => e.NarrativeContradictionIndex).HasPrecision(5, 2);
            });

            // Settlement Authority Posting Assertion entity configuration
            model.Entity<SettlementAuthorityPostingAssertionEntity>(entity =>
            {
                entity.ToTable("settlement_authority_posting_assertions", "settlement_authority");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.AssertionId).IsUnique();
                entity.HasIndex(e => e.EventId);
                entity.HasIndex(e => e.KoreId);
                entity.HasIndex(e => e.UETR);
                entity.HasIndex(e => e.AssertionType);
                entity.HasIndex(e => e.AssertionStatus);
                entity.HasIndex(e => e.BeneficiaryLedger);
                entity.HasIndex(e => e.TreasuryLedger);
                entity.HasIndex(e => e.AssertedAt);
                entity.HasIndex(e => e.IsWithdrawalReady);
                entity.HasIndex(e => e.BankAckId);
                entity.HasIndex(e => e.SlaBreached);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => new { e.KoreId, e.AssertionStatus });
                entity.HasIndex(e => new { e.IsWithdrawalReady, e.AssertionStatus });
                entity.HasIndex(e => new { e.SlaBreached, e.AssertionStatus });
                entity.Property(e => e.Amount).HasPrecision(38, 2);
            });

            // Settlement Authority Evidence Pack entity configuration
            model.Entity<SettlementAuthorityEvidencePackEntity>(entity =>
            {
                entity.ToTable("settlement_authority_evidence_packs", "settlement_authority");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.PackId).IsUnique();
                entity.HasIndex(e => e.EventId);
                entity.HasIndex(e => e.KoreId);
                entity.HasIndex(e => e.UETR);
                entity.HasIndex(e => e.PackType);
                entity.HasIndex(e => e.TargetRegulator);
                entity.HasIndex(e => e.Jurisdiction);
                entity.HasIndex(e => e.BankName);
                entity.HasIndex(e => e.PackStatus);
                entity.HasIndex(e => e.GeneratedAt);
                entity.HasIndex(e => e.IsSubmitted);
                entity.HasIndex(e => e.SubmittedAt);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => new { e.TargetRegulator, e.PackStatus });
                entity.HasIndex(e => new { e.Jurisdiction, e.IsSubmitted });
                entity.HasIndex(e => new { e.BankName, e.PackType });
                entity.Property(e => e.Amount).HasPrecision(38, 2);
            });

            // Settlement Authority Regulator Case entity configuration
            model.Entity<SettlementAuthorityRegulatorCaseEntity>(entity =>
            {
                entity.ToTable("settlement_authority_regulator_cases", "settlement_authority");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.CaseId).IsUnique();
                entity.HasIndex(e => e.EventId);
                entity.HasIndex(e => e.KoreId);
                entity.HasIndex(e => e.UETR);
                entity.HasIndex(e => e.EvidencePackId);
                entity.HasIndex(e => e.Regulator);
                entity.HasIndex(e => e.Jurisdiction);
                entity.HasIndex(e => e.BankName);
                entity.HasIndex(e => e.CaseStatus);
                entity.HasIndex(e => e.SubmissionMode);
                entity.HasIndex(e => e.SubmittedAt);
                entity.HasIndex(e => e.RegulatorCaseNumber);
                entity.HasIndex(e => e.ResolutionStatus);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => new { e.Regulator, e.CaseStatus });
                entity.HasIndex(e => new { e.Jurisdiction, e.SubmissionMode });
                entity.HasIndex(e => new { e.BankName, e.CaseStatus });
                entity.Property(e => e.Amount).HasPrecision(38, 2);
            });

            // Settlement Authority Sentinel Escalation entity configuration
            model.Entity<SettlementAuthoritySentinelEscalationEntity>(entity =>
            {
                entity.ToTable("settlement_authority_sentinel_escalations", "settlement_authority");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.EscalationId).IsUnique();
                entity.HasIndex(e => e.EventId);
                entity.HasIndex(e => e.KoreId);
                entity.HasIndex(e => e.UETR);
                entity.HasIndex(e => e.BankName);
                entity.HasIndex(e => e.CurrentTier);
                entity.HasIndex(e => e.TierName);
                entity.HasIndex(e => e.TriggerType);
                entity.HasIndex(e => e.EscalationStatus);
                entity.HasIndex(e => e.EscalationStartedAt);
                entity.HasIndex(e => e.TierSlaBreached);
                entity.HasIndex(e => e.HumanGateRequired);
                entity.HasIndex(e => e.HumanGateAcknowledged);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => new { e.CurrentTier, e.EscalationStatus });
                entity.HasIndex(e => new { e.BankName, e.EscalationStatus });
                entity.HasIndex(e => new { e.HumanGateRequired, e.HumanGateAcknowledged });
                entity.Property(e => e.Amount).HasPrecision(38, 2);
            });

            // Settlement Authority Force Release Notice entity configuration
            model.Entity<SettlementAuthorityForceReleaseNoticeEntity>(entity =>
            {
                entity.ToTable("settlement_authority_force_release_notices", "settlement_authority");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.NoticeId).IsUnique();
                entity.HasIndex(e => e.EventId);
                entity.HasIndex(e => e.KoreId);
                entity.HasIndex(e => e.UETR);
                entity.HasIndex(e => e.EscalationId);
                entity.HasIndex(e => e.BankName);
                entity.HasIndex(e => e.BankCode);
                entity.HasIndex(e => e.NoticeType);
                entity.HasIndex(e => e.NoticeStatus);
                entity.HasIndex(e => e.GeneratedAt);
                entity.HasIndex(e => e.SentAt);
                entity.HasIndex(e => e.Deadline);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => new { e.BankCode, e.NoticeStatus });
                entity.HasIndex(e => new { e.NoticeType, e.NoticeStatus });
                entity.HasIndex(e => new { e.Deadline, e.NoticeStatus });
                entity.Property(e => e.Amount).HasPrecision(38, 2);
            });

            // Settlement Authority Withdrawal Plan entity configuration
            model.Entity<SettlementAuthorityWithdrawalPlanEntity>(entity =>
            {
                entity.ToTable("settlement_authority_withdrawal_plans", "settlement_authority");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.PlanId).IsUnique();
                entity.HasIndex(e => e.KoreId);
                entity.HasIndex(e => e.PlanName);
                entity.HasIndex(e => e.Strategy);
                entity.HasIndex(e => e.PlanStatus);
                entity.HasIndex(e => e.PlannedAt);
                entity.HasIndex(e => e.ExecutionStartedAt);
                entity.HasIndex(e => e.ExecutionCompletedAt);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => new { e.Strategy, e.PlanStatus });
                entity.HasIndex(e => new { e.PlanStatus, e.PlannedAt });
                entity.Property(e => e.TotalAmount).HasPrecision(38, 2);
            });

            // Settlement Authority Withdrawal Plan Step entity configuration
            model.Entity<SettlementAuthorityWithdrawalPlanStepEntity>(entity =>
            {
                entity.ToTable("settlement_authority_withdrawal_plan_steps", "settlement_authority");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.StepId).IsUnique();
                entity.HasIndex(e => e.PlanId);
                entity.HasIndex(e => e.StepOrder);
                entity.HasIndex(e => e.BankName);
                entity.HasIndex(e => e.BankCode);
                entity.HasIndex(e => e.StepStatus);
                entity.HasIndex(e => e.ScheduledAt);
                entity.HasIndex(e => e.ExecutedAt);
                entity.HasIndex(e => e.IsBlocked);
                entity.HasIndex(e => e.IsAdapted);
                entity.HasIndex(e => e.AssertionId);
                entity.HasIndex(e => e.EvidencePackId);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => new { e.PlanId, e.StepOrder });
                entity.HasIndex(e => new { e.PlanId, e.StepStatus });
                entity.HasIndex(e => new { e.BankCode, e.StepStatus });
                entity.Property(e => e.Amount).HasPrecision(38, 2);
            });

            // Settlement Authority Audit Hash entity configuration (IMMUTABLE)
            model.Entity<SettlementAuthorityAuditHashEntity>(entity =>
            {
                entity.ToTable("settlement_authority_audit_hashes", "settlement_authority");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.HashId).IsUnique();
                entity.HasIndex(e => e.EntityType);
                entity.HasIndex(e => e.EntityId);
                entity.HasIndex(e => e.KoreId);
                entity.HasIndex(e => e.ContentHash);
                entity.HasIndex(e => e.ChainHash);
                entity.HasIndex(e => e.IsBlockchainAnchored);
                entity.HasIndex(e => e.BlockchainAnchoredAt);
                entity.HasIndex(e => e.BlockchainNetwork);
                entity.HasIndex(e => e.BlockchainTxHash);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => new { e.EntityType, e.EntityId });
                entity.HasIndex(e => new { e.IsBlockchainAnchored, e.BlockchainNetwork });
                entity.HasIndex(e => new { e.KoreId, e.EntityType });
            });

            // Microsoft Teams Integration entity configurations (Version 7.7.7)
            // Teams Case entity configuration
            model.Entity<TeamsCaseEntity>(entity =>
            {
                entity.ToTable("teams_case", "teams");
                entity.HasKey(e => e.Id);
                entity.Property(e => e.Amount).HasPrecision(18, 4);
            });

            // Teams Approval entity configuration
            model.Entity<TeamsApprovalEntity>(entity =>
            {
                entity.ToTable("teams_approval", "teams");
                entity.HasKey(e => e.Id);
                entity.HasOne(e => e.Case)
                    .WithMany()
                    .HasForeignKey(e => e.CaseId)
                    .OnDelete(DeleteBehavior.Cascade);
            });

            // Teams Approval Decision entity configuration
            model.Entity<TeamsApprovalDecisionEntity>(entity =>
            {
                entity.ToTable("teams_approval_decision", "teams");
                entity.HasKey(e => e.Id);
                entity.HasOne(e => e.Approval)
                    .WithMany()
                    .HasForeignKey(e => e.ApprovalId)
                    .OnDelete(DeleteBehavior.Cascade);
            });

            // Teams Audit Log entity configuration
            model.Entity<TeamsAuditLogEntity>(entity =>
            {
                entity.ToTable("teams_audit_log", "teams");
                entity.HasKey(e => e.Id);
                entity.HasOne(e => e.Case)
                    .WithMany()
                    .HasForeignKey(e => e.CaseId)
                    .OnDelete(DeleteBehavior.SetNull);
            });

            // Teams Escalation Pack entity configuration
            model.Entity<TeamsEscalationPackEntity>(entity =>
            {
                entity.ToTable("teams_escalation_pack", "teams");
                entity.HasKey(e => e.Id);
                entity.HasOne(e => e.Case)
                    .WithMany()
                    .HasForeignKey(e => e.CaseId)
                    .OnDelete(DeleteBehavior.Cascade);
            });

            // Treasury Crypto Payment Intent entity configuration
            model.Entity<TreasuryCryptoPaymentIntentEntity>(entity =>
            {
                entity.ToTable("treasury_crypto_payment_intents", "treasury_crypto");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.CorrelationId).IsUnique();
                entity.HasIndex(e => e.IdempotencyKey).IsUnique();
                entity.HasIndex(e => e.KoreId);
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.CreatedAt);
                entity.Property(e => e.AmountUsd).HasPrecision(38, 2);
            });

            // Treasury Crypto Fedwire Details entity configuration
            model.Entity<TreasuryCryptoFedwireDetailsEntity>(entity =>
            {
                entity.ToTable("treasury_crypto_fedwire_details", "treasury_crypto");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.TreasuryCryptoPaymentIntentId).IsUnique();
                entity.HasIndex(e => e.FedwireId);
                entity.HasIndex(e => e.IMAD);
                entity.HasIndex(e => e.Status);
                entity.HasOne(e => e.PaymentIntent)
                    .WithOne()
                    .HasForeignKey<TreasuryCryptoFedwireDetailsEntity>(e => e.TreasuryCryptoPaymentIntentId)
                    .OnDelete(DeleteBehavior.Cascade);
                entity.Property(e => e.Amount).HasPrecision(38, 2);
            });

            // Treasury Crypto Liquidity Credit entity configuration
            model.Entity<TreasuryCryptoLiquidityCreditEntity>(entity =>
            {
                entity.ToTable("treasury_crypto_liquidity_credits", "treasury_crypto");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.TreasuryCryptoPaymentIntentId).IsUnique();
                entity.HasIndex(e => e.CreditId);
                entity.HasIndex(e => e.Status);
                entity.HasOne(e => e.PaymentIntent)
                    .WithOne()
                    .HasForeignKey<TreasuryCryptoLiquidityCreditEntity>(e => e.TreasuryCryptoPaymentIntentId)
                    .OnDelete(DeleteBehavior.Cascade);
                entity.Property(e => e.AmountUsd).HasPrecision(38, 2);
            });

            // Treasury Crypto Market Order entity configuration
            model.Entity<TreasuryCryptoMarketOrderEntity>(entity =>
            {
                entity.ToTable("treasury_crypto_market_orders", "treasury_crypto");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.TreasuryCryptoLiquidityCreditId).IsUnique();
                entity.HasIndex(e => e.OrderId);
                entity.HasIndex(e => e.ExternalOrderId);
                entity.HasIndex(e => e.Status);
                entity.HasOne(e => e.LiquidityCredit)
                    .WithOne()
                    .HasForeignKey<TreasuryCryptoMarketOrderEntity>(e => e.TreasuryCryptoLiquidityCreditId)
                    .OnDelete(DeleteBehavior.Cascade);
                entity.Property(e => e.QuoteAmountUsd).HasPrecision(38, 2);
                entity.Property(e => e.FilledAmount).HasPrecision(38, 8);
                entity.Property(e => e.AvgPrice).HasPrecision(38, 8);
                entity.Property(e => e.Fee).HasPrecision(38, 8);
            });

            // Treasury Crypto Withdrawal entity configuration
            model.Entity<TreasuryCryptoWithdrawalEntity>(entity =>
            {
                entity.ToTable("treasury_crypto_withdrawals", "treasury_crypto");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.TreasuryCryptoMarketOrderId).IsUnique();
                entity.HasIndex(e => e.WithdrawalId);
                entity.HasIndex(e => e.ExternalWithdrawalId);
                entity.HasIndex(e => e.TxId);
                entity.HasIndex(e => e.Status);
                entity.HasOne(e => e.MarketOrder)
                    .WithOne()
                    .HasForeignKey<TreasuryCryptoWithdrawalEntity>(e => e.TreasuryCryptoMarketOrderId)
                    .OnDelete(DeleteBehavior.Cascade);
                entity.Property(e => e.Amount).HasPrecision(38, 8);
                entity.Property(e => e.Fee).HasPrecision(38, 8);
            });

            // Treasury Crypto Approval Record entity configuration
            model.Entity<TreasuryCryptoApprovalRecordEntity>(entity =>
            {
                entity.ToTable("treasury_crypto_approval_records", "treasury_crypto");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.TreasuryCryptoPaymentIntentId);
                entity.HasIndex(e => e.ApproverKoreId);
                entity.HasIndex(e => new { e.TreasuryCryptoPaymentIntentId, e.ApproverKoreId }).IsUnique();
                entity.HasOne(e => e.PaymentIntent)
                    .WithMany()
                    .HasForeignKey(e => e.TreasuryCryptoPaymentIntentId)
                    .OnDelete(DeleteBehavior.Cascade);
            });

            // Treasury Crypto Audit Trail entity configuration
            model.Entity<TreasuryCryptoAuditTrailEntity>(entity =>
            {
                entity.ToTable("treasury_crypto_audit_trail", "treasury_crypto");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.CorrelationId);
                entity.HasIndex(e => e.EventType);
                entity.HasIndex(e => e.EntityType);
                entity.HasIndex(e => e.CreatedAt);
            });

            // Treasury Crypto State Transition entity configuration
            model.Entity<TreasuryCryptoStateTransitionEntity>(entity =>
            {
                entity.ToTable("treasury_crypto_state_transitions", "treasury_crypto");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.TreasuryCryptoPaymentIntentId);
                entity.HasIndex(e => e.TransitionedAt);
                entity.HasOne(e => e.PaymentIntent)
                    .WithMany()
                    .HasForeignKey(e => e.TreasuryCryptoPaymentIntentId)
                    .OnDelete(DeleteBehavior.Cascade);
            });

            // ============================================================================
            // Rail Sync + Matching + Reconciliation Control Plane entities (Version 7.7.7)
            // Per Rail Sync specification: Rail-agnostic, deterministic, survivable reconciliation
            // ============================================================================

            // Canonical Payment entity configuration
            model.Entity<CanonicalPaymentEntity>(entity =>
            {
                entity.ToTable("canonical_payment", "railsync");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.KoreId).IsUnique();
                entity.HasIndex(e => e.Uetr);
                entity.HasIndex(e => e.Direction);
                entity.HasIndex(e => e.Corridor);
                entity.HasIndex(e => e.FinalityState);
                entity.HasIndex(e => e.Classification);
                entity.HasIndex(e => e.ValueDateExpected);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => e.EconomicFinality);
                entity.HasIndex(e => e.RailSyncState);
                entity.Property(e => e.ExpectedGrossAmount).HasPrecision(20, 4);
                entity.Property(e => e.ExpectedNetAmount).HasPrecision(20, 4);
                entity.Property(e => e.TotalFees).HasPrecision(18, 4);
                entity.Property(e => e.MetadataJson).HasColumnType(jsonColumnType);
            });

            // External Event entity configuration (append-only log)
            model.Entity<ExternalEventEntity>(entity =>
            {
                entity.ToTable("external_event", "railsync");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.IdempotencyKey).IsUnique();
                entity.HasIndex(e => e.Source);
                entity.HasIndex(e => e.EventType);
                entity.HasIndex(e => e.ReceivedAt);
                entity.HasIndex(e => e.EventTimeRaw);
                entity.HasIndex(e => e.Processed);
                entity.HasIndex(e => new { e.Source, e.EventType });
                entity.HasIndex(e => new { e.Source, e.ReceivedAt });
                entity.Property(e => e.Amount).HasPrecision(20, 4);
                entity.Property(e => e.RawPayload).HasColumnType(jsonColumnType);
                entity.Property(e => e.NormalizedPayload).HasColumnType(jsonColumnType);
                entity.Property(e => e.MetadataJson).HasColumnType(jsonColumnType);
            });

            // Artifact Link entity configuration (many-to-many mapping)
            model.Entity<ArtifactLinkEntity>(entity =>
            {
                entity.ToTable("artifact_link", "railsync");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.PaymentId);
                entity.HasIndex(e => e.ExternalEventId);
                entity.HasIndex(e => e.MatchStrength);
                entity.HasIndex(e => e.ConfidenceScore);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => new { e.PaymentId, e.ExternalEventId }).IsUnique();
                entity.Property(e => e.ConfidenceScore).HasPrecision(5, 4);
                entity.Property(e => e.AmountVariance).HasPrecision(20, 4);
                entity.Property(e => e.MatchedValuesJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.MetadataJson).HasColumnType(jsonColumnType);
                entity.HasOne(e => e.Payment)
                    .WithMany(p => p.ArtifactLinks)
                    .HasForeignKey(e => e.PaymentId)
                    .OnDelete(DeleteBehavior.Cascade);
                entity.HasOne(e => e.ExternalEvent)
                    .WithMany(ev => ev.ArtifactLinks)
                    .HasForeignKey(e => e.ExternalEventId)
                    .OnDelete(DeleteBehavior.Cascade);
            });

            // Reconciliation Break entity configuration
            model.Entity<ReconciliationBreakEntity>(entity =>
            {
                entity.ToTable("reconciliation_break", "railsync");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.BreakType);
                entity.HasIndex(e => e.Severity);
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.OwnerQueue);
                entity.HasIndex(e => e.OpenedAt);
                entity.HasIndex(e => e.SlaDeadline);
                entity.HasIndex(e => e.AgeBucket);
                entity.HasIndex(e => e.PaymentId);
                entity.HasIndex(e => new { e.Status, e.Severity });
                entity.HasIndex(e => new { e.Status, e.SlaDeadline });
                entity.HasIndex(e => new { e.OwnerQueue, e.Status });
                entity.Property(e => e.ExpectedAmount).HasPrecision(20, 4);
                entity.Property(e => e.ActualAmount).HasPrecision(20, 4);
                entity.Property(e => e.AmountVariance).HasPrecision(20, 4);
                entity.Property(e => e.EvidenceBundleJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.AuditTrailJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.MetadataJson).HasColumnType(jsonColumnType);
                entity.HasOne(e => e.Payment)
                    .WithMany(p => p.ReconciliationBreaks)
                    .HasForeignKey(e => e.PaymentId)
                    .OnDelete(DeleteBehavior.SetNull);
            });

            // Idempotency Key entity configuration (dedupe store)
            model.Entity<IdempotencyKeyEntity>(entity =>
            {
                entity.ToTable("idempotency_key", "railsync");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.IdempotencyKey).IsUnique();
                entity.HasIndex(e => e.Source);
                entity.HasIndex(e => e.EventType);
                entity.HasIndex(e => e.FirstSeenAt);
                entity.HasIndex(e => new { e.Source, e.EventType });
                entity.Property(e => e.KeyComponentsJson).HasColumnType(jsonColumnType);
            });

            // Evidence Bundle entity configuration
            model.Entity<EvidenceBundleEntity>(entity =>
            {
                entity.ToTable("evidence_bundle", "railsync");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.PaymentId);
                entity.HasIndex(e => e.BundleType);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => e.ExportedForAudit);
                entity.HasIndex(e => e.ExportedForRegulator);
                entity.Property(e => e.ExternalEventsJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.SettlementConfirmationsJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.StatementLinesJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.GlPostingsJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.SubledgerPostingsJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.MatchingDecisionsJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.BreakHistoryJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.StateTransitionsJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.ReversalsJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.ComplianceChecksJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.RiskAssessmentsJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.TimelineJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.SummaryJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.MetadataJson).HasColumnType(jsonColumnType);
                entity.HasOne(e => e.Payment)
                    .WithMany()
                    .HasForeignKey(e => e.PaymentId)
                    .OnDelete(DeleteBehavior.Cascade);
            });

            // Reversal entity configuration
            model.Entity<ReversalEntity>(entity =>
            {
                entity.ToTable("reversal", "railsync");
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.OriginalPaymentId);
                entity.HasIndex(e => e.ReversalType);
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => e.RecoveryConfirmed);
                entity.Property(e => e.OriginalAmount).HasPrecision(20, 4);
                entity.Property(e => e.RecoveredAmount).HasPrecision(20, 4);
                entity.Property(e => e.RecoveryEvidenceJson).HasColumnType(jsonColumnType);
                entity.Property(e => e.MetadataJson).HasColumnType(jsonColumnType);
                entity.HasOne(e => e.OriginalPayment)
                    .WithMany()
                    .HasForeignKey(e => e.OriginalPaymentId)
                    .OnDelete(DeleteBehavior.Cascade);
                entity.HasOne(e => e.Break)
                    .WithMany()
                    .HasForeignKey(e => e.BreakId)
                    .OnDelete(DeleteBehavior.SetNull);
            });

            model.Entity<BankApplicationEntity>(entity =>
            {
                entity.ToTable("bank_applications");
                entity.HasKey(e => e.ApplicationId);
                entity.Property(e => e.ApplicationId).HasMaxLength(64);
                entity.Property(e => e.InstitutionName).HasMaxLength(256).IsRequired();
                entity.Property(e => e.InstitutionType).HasMaxLength(64);
                entity.Property(e => e.SwiftBic).HasMaxLength(16);
                entity.Property(e => e.LegalEntityIdentifier).HasMaxLength(32);
                entity.Property(e => e.RegistrationNumber).HasMaxLength(64);
                entity.Property(e => e.JurisdictionCountry).HasMaxLength(4);
                entity.Property(e => e.HeadquartersAddress).HasMaxLength(512);
                entity.Property(e => e.Website).HasMaxLength(256);
                entity.Property(e => e.RailsCapabilities).HasColumnType(jsonColumnType);
                entity.Property(e => e.ContactMatrix).HasColumnType(jsonColumnType);
                entity.Property(e => e.ComplianceStack).HasColumnType(jsonColumnType);
                entity.Property(e => e.IpRanges).HasColumnType(jsonColumnType);
                entity.Property(e => e.RequestedModules).HasColumnType(jsonColumnType);
                entity.Property(e => e.Documents).HasColumnType(jsonColumnType);
                entity.Property(e => e.RiskScore).HasColumnType("decimal(5,2)");
                entity.Property(e => e.Status).HasMaxLength(32).HasDefaultValue("draft");
                entity.Property(e => e.ValidationResult).HasMaxLength(64);
                entity.Property(e => e.ValidationDetails).HasColumnType(jsonColumnType);
                entity.Property(e => e.IdempotencyKey).HasMaxLength(128);
                entity.Property(e => e.SubmittedByEmail).HasMaxLength(256);
                entity.Property(e => e.SubmittedByName).HasMaxLength(256);
                entity.Property(e => e.SubmittedByIp).HasMaxLength(64);
                entity.Property(e => e.ReviewedBy).HasMaxLength(256);
                entity.Property(e => e.ReviewNotes).HasMaxLength(2048);
                entity.Property(e => e.TrackingUrl).HasMaxLength(512);
                entity.Property(e => e.AuditHash).HasMaxLength(64);
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.IdempotencyKey).IsUnique();
                entity.HasIndex(e => e.JurisdictionCountry);
                entity.HasIndex(e => e.SubmittedByEmail);
            });

            model.Entity<BankApplicationDocumentEntity>(entity =>
            {
                entity.ToTable("bank_application_documents");
                entity.HasKey(e => e.DocumentId);
                entity.Property(e => e.DocumentId).HasMaxLength(64);
                entity.Property(e => e.ApplicationId).HasMaxLength(64).IsRequired();
                entity.Property(e => e.FileName).HasMaxLength(256);
                entity.Property(e => e.ContentType).HasMaxLength(128);
                entity.Property(e => e.FileHash).HasMaxLength(128);
                entity.Property(e => e.BlobStoragePath).HasMaxLength(512);
                entity.Property(e => e.ScanStatus).HasMaxLength(32).HasDefaultValue("pending");
                entity.Property(e => e.ScanResult).HasMaxLength(512);
                entity.Property(e => e.DocumentType).HasMaxLength(64);
                entity.Property(e => e.IsEncrypted).HasDefaultValue(true);
                entity.HasIndex(e => e.ApplicationId);
            });

            model.Entity<BankApplicationStateTransitionEntity>(entity =>
            {
                entity.ToTable("bank_application_state_transitions");
                entity.HasKey(e => e.Id);
                entity.Property(e => e.Id).ValueGeneratedOnAdd();
                entity.Property(e => e.ApplicationId).HasMaxLength(64).IsRequired();
                entity.Property(e => e.FromStatus).HasMaxLength(32);
                entity.Property(e => e.ToStatus).HasMaxLength(32);
                entity.Property(e => e.TriggeredBy).HasMaxLength(256);
                entity.Property(e => e.Reason).HasMaxLength(1024);
                entity.Property(e => e.AuditHash).HasMaxLength(64);
                entity.HasIndex(e => e.ApplicationId);
            });

            model.Entity<BankApplicationAuditEventEntity>(entity =>
            {
                entity.ToTable("bank_application_audit_events");
                entity.HasKey(e => e.Id);
                entity.Property(e => e.Id).ValueGeneratedOnAdd();
                entity.Property(e => e.ApplicationId).HasMaxLength(64).IsRequired();
                entity.Property(e => e.EventType).HasMaxLength(128);
                entity.Property(e => e.Actor).HasMaxLength(256);
                entity.Property(e => e.EventData).HasColumnType(jsonColumnType);
                entity.Property(e => e.IpAddress).HasMaxLength(64);
                entity.Property(e => e.AuditHash).HasMaxLength(64);
                entity.HasIndex(e => e.ApplicationId);
                entity.HasIndex(e => e.EventType);
            });

            model.Entity<TenantProvisionEntity>(entity =>
            {
                entity.ToTable("tenant_provisions");
                entity.HasKey(e => e.TenantId);
                entity.Property(e => e.TenantId).HasMaxLength(64);
                entity.Property(e => e.ApplicationId).HasMaxLength(64).IsRequired();
                entity.Property(e => e.InstitutionName).HasMaxLength(256).IsRequired();
                entity.Property(e => e.BankSlug).HasMaxLength(128).IsRequired();
                entity.Property(e => e.PrimaryDomain).HasMaxLength(256).IsRequired();
                entity.Property(e => e.AdminDomain).HasMaxLength(256).IsRequired();
                entity.Property(e => e.Status).HasMaxLength(32).HasDefaultValue("pending");
                entity.Property(e => e.DirectoryListing).HasColumnType(jsonColumnType);
                entity.Property(e => e.OnboardingPortals).HasColumnType(jsonColumnType);
                entity.Property(e => e.DnsRecords).HasColumnType(jsonColumnType);
                entity.Property(e => e.TlsCertificates).HasColumnType(jsonColumnType);
                entity.Property(e => e.IngressConfig).HasColumnType(jsonColumnType);
                entity.Property(e => e.AuditHash).HasMaxLength(64);
                entity.HasIndex(e => e.ApplicationId).IsUnique();
                entity.HasIndex(e => e.BankSlug).IsUnique();
                entity.HasIndex(e => e.Status);
            });

            model.Entity<TenantCredentialEntity>(entity =>
            {
                entity.ToTable("tenant_credentials");
                entity.HasKey(e => e.CredentialId);
                entity.Property(e => e.CredentialId).HasMaxLength(64);
                entity.Property(e => e.TenantId).HasMaxLength(64).IsRequired();
                entity.Property(e => e.CredentialType).HasMaxLength(64).IsRequired();
                entity.Property(e => e.AdminEmail).HasMaxLength(256).IsRequired();
                entity.Property(e => e.AdminName).HasMaxLength(256);
                entity.Property(e => e.JwtConfig).HasColumnType(jsonColumnType);
                entity.Property(e => e.MtlsCertificateInfo).HasColumnType(jsonColumnType);
                entity.Property(e => e.LickSignatureConfig).HasColumnType(jsonColumnType);
                entity.Property(e => e.IpAllowlist).HasColumnType(jsonColumnType);
                entity.Property(e => e.Status).HasMaxLength(32).HasDefaultValue("active");
                entity.Property(e => e.AuditHash).HasMaxLength(64);
                entity.HasIndex(e => e.TenantId);
                entity.HasIndex(e => e.AdminEmail);
                entity.HasIndex(e => e.Status);
            });

            model.Entity<RailProvisionEntity>(entity =>
            {
                entity.ToTable("rail_provisions");
                entity.HasKey(e => e.RailId);
                entity.Property(e => e.RailId).HasMaxLength(64);
                entity.Property(e => e.TenantId).HasMaxLength(64).IsRequired();
                entity.Property(e => e.RailType).HasMaxLength(64).IsRequired();
                entity.Property(e => e.RailName).HasMaxLength(128).IsRequired();
                entity.Property(e => e.Status).HasMaxLength(32).HasDefaultValue("provisioning");
                entity.Property(e => e.ConnectionConfig).HasColumnType(jsonColumnType);
                entity.Property(e => e.Capabilities).HasColumnType(jsonColumnType);
                entity.Property(e => e.SyncState).HasColumnType(jsonColumnType);
                entity.Property(e => e.LastSyncStatus).HasMaxLength(64);
                entity.Property(e => e.AuditHash).HasMaxLength(64);
                entity.HasIndex(e => e.TenantId);
                entity.HasIndex(e => e.RailType);
                entity.HasIndex(e => e.Status);
            });

            model.Entity<SettlementConfigurationEntity>(entity =>
            {
                entity.ToTable("settlement_configurations");
                entity.HasKey(e => e.ConfigId);
                entity.Property(e => e.ConfigId).HasMaxLength(64);
                entity.Property(e => e.TenantId).HasMaxLength(64).IsRequired();
                entity.Property(e => e.RailId).HasMaxLength(64).IsRequired();
                entity.Property(e => e.SettlementWindows).HasColumnType(jsonColumnType);
                entity.Property(e => e.CutoffTimes).HasColumnType(jsonColumnType);
                entity.Property(e => e.CurrencyMappings).HasColumnType(jsonColumnType);
                entity.Property(e => e.CounterpartyMappings).HasColumnType(jsonColumnType);
                entity.Property(e => e.RoutingLogic).HasColumnType(jsonColumnType);
                entity.Property(e => e.CapabilityFlags).HasColumnType(jsonColumnType);
                entity.Property(e => e.DefaultCurrency).HasMaxLength(16);
                entity.Property(e => e.SettlementMode).HasMaxLength(64);
                entity.Property(e => e.Status).HasMaxLength(32).HasDefaultValue("active");
                entity.Property(e => e.AuditHash).HasMaxLength(64);
                entity.HasIndex(e => e.TenantId);
                entity.HasIndex(e => e.RailId);
            });

            model.Entity<ConfigMapEntryEntity>(entity =>
            {
                entity.ToTable("config_map_entries");
                entity.HasKey(e => e.EntryId);
                entity.Property(e => e.EntryId).HasMaxLength(64);
                entity.Property(e => e.TenantId).HasMaxLength(64).IsRequired();
                entity.Property(e => e.ConfigType).HasMaxLength(64).IsRequired();
                entity.Property(e => e.ConfigKey).HasMaxLength(256).IsRequired();
                entity.Property(e => e.ConfigValue).HasColumnType(jsonColumnType);
                entity.Property(e => e.Status).HasMaxLength(32).HasDefaultValue("active");
                entity.Property(e => e.ModifiedBy).HasMaxLength(256);
                entity.Property(e => e.ChangeReason).HasMaxLength(512);
                entity.Property(e => e.PreviousValue).HasColumnType(jsonColumnType);
                entity.Property(e => e.AuditHash).HasMaxLength(64);
                entity.HasIndex(e => e.TenantId);
                entity.HasIndex(e => new { e.TenantId, e.ConfigType, e.ConfigKey });
                entity.HasIndex(e => e.Status);
            });

            model.Entity<ModuleRegistrationEntity>(entity =>
            {
                entity.ToTable("module_registrations");
                entity.HasKey(e => e.ModuleId);
                entity.Property(e => e.ModuleId).HasMaxLength(64);
                entity.Property(e => e.TenantId).HasMaxLength(64).IsRequired();
                entity.Property(e => e.ModuleName).HasMaxLength(128).IsRequired();
                entity.Property(e => e.ModuleType).HasMaxLength(64).IsRequired();
                entity.Property(e => e.Version).HasMaxLength(32);
                entity.Property(e => e.Status).HasMaxLength(32).HasDefaultValue("registered");
                entity.Property(e => e.Configuration).HasColumnType(jsonColumnType);
                entity.Property(e => e.Metrics).HasColumnType(jsonColumnType);
                entity.Property(e => e.HealthStatus).HasColumnType(jsonColumnType);
                entity.Property(e => e.Endpoint).HasMaxLength(256);
                entity.Property(e => e.AuditHash).HasMaxLength(64);
                entity.HasIndex(e => e.TenantId);
                entity.HasIndex(e => e.ModuleType);
                entity.HasIndex(e => e.Status);
            });

            model.Entity<ReportSubscriptionEntity>(entity =>
            {
                entity.ToTable("report_subscriptions");
                entity.HasKey(e => e.SubscriptionId);
                entity.Property(e => e.SubscriptionId).HasMaxLength(64);
                entity.Property(e => e.TenantId).HasMaxLength(64).IsRequired();
                entity.Property(e => e.ReportName).HasMaxLength(128).IsRequired();
                entity.Property(e => e.ReportType).HasMaxLength(64).IsRequired();
                entity.Property(e => e.Schedule).HasMaxLength(64);
                entity.Property(e => e.Recipients).HasColumnType(jsonColumnType);
                entity.Property(e => e.Filters).HasColumnType(jsonColumnType);
                entity.Property(e => e.Parameters).HasColumnType(jsonColumnType);
                entity.Property(e => e.OutputFormat).HasMaxLength(32);
                entity.Property(e => e.Status).HasMaxLength(32).HasDefaultValue("active");
                entity.Property(e => e.AuditHash).HasMaxLength(64);
                entity.HasIndex(e => e.TenantId);
                entity.HasIndex(e => e.ReportType);
                entity.HasIndex(e => e.Status);
            });

            model.Entity<ReportArtifactEntity>(entity =>
            {
                entity.ToTable("report_artifacts");
                entity.HasKey(e => e.ArtifactId);
                entity.Property(e => e.ArtifactId).HasMaxLength(64);
                entity.Property(e => e.SubscriptionId).HasMaxLength(64).IsRequired();
                entity.Property(e => e.TenantId).HasMaxLength(64).IsRequired();
                entity.Property(e => e.ReportName).HasMaxLength(128).IsRequired();
                entity.Property(e => e.OutputFormat).HasMaxLength(32);
                entity.Property(e => e.StoragePath).HasMaxLength(512);
                entity.Property(e => e.Status).HasMaxLength(32).HasDefaultValue("generated");
                entity.Property(e => e.AuditHash).HasMaxLength(64);
                entity.HasIndex(e => e.SubscriptionId);
                entity.HasIndex(e => e.TenantId);
            });

            // Sentinel anomaly document store: existing fabric.sentinel_* tables
            // (db/azure-sql/002_fabric_api_parity.sql).
            model.Entity<SentinelAnomalyEntity>(entity =>
            {
                entity.ToTable("sentinel_anomalies", "fabric");
                entity.HasKey(e => e.Id);
                entity.Property(e => e.Id).HasColumnName("id").ValueGeneratedOnAdd();
                entity.Property(e => e.AnomalyId).HasColumnName("anomaly_id").HasMaxLength(64).IsRequired();
                entity.Property(e => e.EpochId).HasColumnName("epoch_id").HasMaxLength(64);
                entity.Property(e => e.VaultId).HasColumnName("vault_id").HasMaxLength(100);
                entity.Property(e => e.AnomalyType).HasColumnName("anomaly_type").HasMaxLength(50).IsRequired();
                entity.Property(e => e.Severity).HasColumnName("severity").HasMaxLength(30).IsRequired();
                entity.Property(e => e.Status).HasColumnName("status").HasMaxLength(30).IsRequired();
                entity.Property(e => e.Description).HasColumnName("description").HasMaxLength(1000);
                entity.Property(e => e.DetectedAt).HasColumnName("detected_at").HasColumnType("datetime2");
                entity.Property(e => e.EvidenceJson).HasColumnName("evidence_json").HasColumnType(jsonColumnType);
                entity.HasIndex(e => e.AnomalyId).IsUnique().HasDatabaseName("UQ_sentinel_anomaly");
                entity.HasIndex(e => e.Status).HasDatabaseName("IX_sentinel_anom_status");
            });

            model.Entity<SentinelPendingTransactionEntity>(entity =>
            {
                entity.ToTable("sentinel_pending_transactions", "fabric");
                entity.HasKey(e => e.Id);
                entity.Property(e => e.Id).HasColumnName("id").ValueGeneratedOnAdd();
                entity.Property(e => e.VaultId).HasColumnName("vault_id").HasMaxLength(100).IsRequired();
                entity.Property(e => e.EpochId).HasColumnName("epoch_id").HasMaxLength(64).IsRequired();
                entity.Property(e => e.EvidenceJson).HasColumnName("evidence_json").HasColumnType(jsonColumnType).IsRequired();
                entity.HasIndex(e => new { e.VaultId, e.EpochId }).HasDatabaseName("IX_sentinel_pending_vault");
            });

            model.Entity<SentinelTransactionStateEntity>(entity =>
            {
                entity.ToTable("sentinel_transaction_states", "fabric");
                entity.HasKey(e => e.TransactionId);
                entity.Property(e => e.TransactionId).HasColumnName("transaction_id").HasMaxLength(100);
                entity.Property(e => e.StateJson).HasColumnName("state_json").HasColumnType(jsonColumnType).IsRequired();
            });

            model.Entity<SentinelLockStateEntity>(entity =>
            {
                entity.ToTable("sentinel_lock_states", "fabric");
                entity.HasKey(e => new { e.TransactionId, e.VaultId });
                entity.Property(e => e.TransactionId).HasColumnName("transaction_id").HasMaxLength(100);
                entity.Property(e => e.VaultId).HasColumnName("vault_id").HasMaxLength(100);
                entity.Property(e => e.StateJson).HasColumnName("state_json").HasColumnType(jsonColumnType).IsRequired();
            });

            model.Entity<SentinelBalanceStateEntity>(entity =>
            {
                entity.ToTable("sentinel_balance_states", "fabric");
                entity.HasKey(e => e.Id);
                entity.Property(e => e.Id).HasColumnName("id").ValueGeneratedOnAdd();
                entity.Property(e => e.VaultId).HasColumnName("vault_id").HasMaxLength(100).IsRequired();
                entity.Property(e => e.RecordedAt).HasColumnName("recorded_at").HasColumnType("datetime2");
                entity.Property(e => e.StateJson).HasColumnName("state_json").HasColumnType(jsonColumnType).IsRequired();
                entity.HasIndex(e => new { e.VaultId, e.RecordedAt }).HasDatabaseName("IX_sentinel_balance_vault");
            });

            model.Entity<SentinelChatConversationEntity>(entity =>
            {
                entity.ToTable("sentinel_chat_conversations");
                entity.HasKey(e => e.ConversationId);
                entity.Property(e => e.ConversationId).HasMaxLength(64);
                entity.Property(e => e.TenantId).HasMaxLength(64).IsRequired();
                entity.Property(e => e.UserId).HasMaxLength(256).IsRequired();
                entity.Property(e => e.Persona).HasMaxLength(64).IsRequired();
                entity.Property(e => e.Status).HasMaxLength(32).HasDefaultValue("active");
                entity.Property(e => e.AssignedTo).HasMaxLength(64);
                entity.Property(e => e.Priority).HasMaxLength(32);
                entity.Property(e => e.EscalatedTo).HasMaxLength(256);
                entity.Property(e => e.Subject).HasMaxLength(512);
                entity.Property(e => e.Tags).HasColumnType(jsonColumnType);
                entity.Property(e => e.RbacContext).HasColumnType(jsonColumnType);
                entity.Property(e => e.AuditHash).HasMaxLength(64);
                entity.HasIndex(e => e.TenantId);
                entity.HasIndex(e => e.Persona);
                entity.HasIndex(e => e.Status);
            });

            model.Entity<SentinelChatMessageEntity>(entity =>
            {
                entity.ToTable("sentinel_chat_messages");
                entity.HasKey(e => e.Id);
                entity.Property(e => e.Id).ValueGeneratedOnAdd();
                entity.Property(e => e.ConversationId).HasMaxLength(64).IsRequired();
                entity.Property(e => e.SenderId).HasMaxLength(256).IsRequired();
                entity.Property(e => e.SenderType).HasMaxLength(32).IsRequired();
                entity.Property(e => e.Attachments).HasColumnType(jsonColumnType);
                entity.Property(e => e.Metadata).HasColumnType(jsonColumnType);
                entity.Property(e => e.AuditHash).HasMaxLength(64);
                entity.HasIndex(e => e.ConversationId);
            });

            model.Entity<SreSloDefinitionEntity>(entity =>
            {
                entity.ToTable("sre_slo_definitions");
                entity.HasKey(e => e.SloId);
                entity.Property(e => e.SloId).HasMaxLength(64);
                entity.Property(e => e.TenantId).HasMaxLength(64).IsRequired();
                entity.Property(e => e.ServiceName).HasMaxLength(128).IsRequired();
                entity.Property(e => e.MetricName).HasMaxLength(64).IsRequired();
                entity.Property(e => e.TargetValue).HasColumnType("decimal(10,4)");
                entity.Property(e => e.TargetUnit).HasMaxLength(16);
                entity.Property(e => e.CurrentValue).HasColumnType("decimal(10,4)");
                entity.Property(e => e.Status).HasMaxLength(32).HasDefaultValue("healthy");
                entity.Property(e => e.AlertConfig).HasColumnType(jsonColumnType);
                entity.Property(e => e.ErrorBudget).HasColumnType(jsonColumnType);
                entity.Property(e => e.AuditHash).HasMaxLength(64);
                entity.HasIndex(e => e.TenantId);
                entity.HasIndex(e => e.ServiceName);
                entity.HasIndex(e => e.Status);
            });

            model.Entity<SreMetricsSnapshotEntity>(entity =>
            {
                entity.ToTable("sre_metrics_snapshots");
                entity.HasKey(e => e.Id);
                entity.Property(e => e.Id).ValueGeneratedOnAdd();
                entity.Property(e => e.TenantId).HasMaxLength(64).IsRequired();
                entity.Property(e => e.ServiceName).HasMaxLength(128).IsRequired();
                entity.Property(e => e.MetricName).HasMaxLength(64).IsRequired();
                entity.Property(e => e.Value).HasColumnType("decimal(18,6)");
                entity.Property(e => e.Labels).HasColumnType(jsonColumnType);
                entity.HasIndex(e => new { e.TenantId, e.ServiceName, e.RecordedAt });
            });

            model.Entity<RailMaturityScoreEntity>(entity =>
            {
                entity.ToTable("rail_maturity_scores");
                entity.HasKey(e => e.ScoreId);
                entity.Property(e => e.ScoreId).HasMaxLength(64);
                entity.Property(e => e.TenantId).HasMaxLength(64).IsRequired();
                entity.Property(e => e.RailId).HasMaxLength(64).IsRequired();
                entity.Property(e => e.OverallScore).HasColumnType("decimal(5,2)");
                entity.Property(e => e.ConnectivityScore).HasColumnType("decimal(5,2)");
                entity.Property(e => e.RealTimeCapabilityScore).HasColumnType("decimal(5,2)");
                entity.Property(e => e.SecurityScore).HasColumnType("decimal(5,2)");
                entity.Property(e => e.SyncReliabilityScore).HasColumnType("decimal(5,2)");
                entity.Property(e => e.ObservabilityScore).HasColumnType("decimal(5,2)");
                entity.Property(e => e.AutomationScore).HasColumnType("decimal(5,2)");
                entity.Property(e => e.ResilienceScore).HasColumnType("decimal(5,2)");
                entity.Property(e => e.DimensionDetails).HasColumnType(jsonColumnType);
                entity.Property(e => e.Roadmap).HasColumnType(jsonColumnType);
                entity.Property(e => e.QuickWins).HasColumnType(jsonColumnType);
                entity.Property(e => e.MediumUpgrades).HasColumnType(jsonColumnType);
                entity.Property(e => e.ArchitectureUpgrades).HasColumnType(jsonColumnType);
                entity.Property(e => e.AuditHash).HasMaxLength(64);
                entity.HasIndex(e => e.TenantId);
                entity.HasIndex(e => e.RailId);
                entity.HasIndex(e => new { e.TenantId, e.RailId, e.ScoredAt });
            });

            model.Entity<PlatformAuditTrailEntity>(entity =>
            {
                entity.ToTable("platform_audit_trail");
                entity.HasKey(e => e.Id);
                entity.Property(e => e.Id).ValueGeneratedOnAdd();
                entity.Property(e => e.TenantId).HasMaxLength(64).IsRequired();
                entity.Property(e => e.EntityType).HasMaxLength(64).IsRequired();
                entity.Property(e => e.EntityId).HasMaxLength(64).IsRequired();
                entity.Property(e => e.EventType).HasMaxLength(128).IsRequired();
                entity.Property(e => e.Actor).HasMaxLength(256).IsRequired();
                entity.Property(e => e.EventData).HasColumnType(jsonColumnType);
                entity.Property(e => e.PreviousState).HasColumnType(jsonColumnType);
                entity.Property(e => e.NewState).HasColumnType(jsonColumnType);
                entity.Property(e => e.IpAddress).HasMaxLength(64);
                entity.Property(e => e.AuditHash).HasMaxLength(64);
                entity.HasIndex(e => e.TenantId);
                entity.HasIndex(e => new { e.EntityType, e.EntityId });
                entity.HasIndex(e => e.EventType);
                entity.HasIndex(e => e.OccurredAt);
            });

            // Migrated module domains contribute their entity configuration via
            // IEntityTypeConfiguration<T> classes under Data/Configuration — one
            // file set per module, discovered automatically so the shared context
            // file is never edited for a fold-in. Must run before the SQL Server
            // post-pass below so those entities' store types are rewritten too.

            // KORE-TRANSFER-HOLD-MANAGEMENT-V2 — transfer holds live in the
            // settlement schema so revalidation reads one consistent domain.
            model.Entity<TransferHoldEntity>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.HoldId).IsUnique();
                entity.HasIndex(e => e.TransferId);
                entity.HasIndex(e => e.State);
                entity.HasIndex(e => new { e.TransferId, e.State });
                entity.HasIndex(e => e.PlacedAtUtc);
            });

            // KORE-TRANSFER-HOLD-MANAGEMENT-V2 — transfer holds live in the
            // settlement schema so revalidation reads one consistent domain.
            model.Entity<TransferHoldEntity>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.HoldId).IsUnique();
                entity.HasIndex(e => e.TransferId);
                entity.HasIndex(e => e.State);
                entity.HasIndex(e => new { e.TransferId, e.State });
                entity.HasIndex(e => e.PlacedAtUtc);
            });

            // Post-pass: entities also pin PostgreSQL store types via
            // [Column(TypeName=...)] attributes and fluent calls outside this
            // method. Rewrite any that remain to SqlServer equivalents.
            foreach (var entityType in model.Model.GetEntityTypes())
            foreach (var property in entityType.GetProperties())
            {
                var columnType = property.GetColumnType();
                var mapped = columnType switch
                {
                    "jsonb" or "text" or "text[]" => "nvarchar(max)",
                    "uuid" => "uniqueidentifier",
                    "timestamptz" or "timestamp with time zone" or "timestamp without time zone" => "datetime2",
                    "bytea" => "varbinary(max)",
                    _ => columnType
                };
                if (!string.Equals(mapped, columnType, StringComparison.Ordinal))
                    property.SetColumnType(mapped);
            }

            // SQL Server rejects cascade/set-null referential actions that
            // produce cycles or multiple cascade paths (PostgreSQL allows
            // them). Map to the Client* behaviours: EF still performs the
            // cascade/null fixup on tracked entities while the database
            // keeps plain referential integrity (fail-closed deletes).
            foreach (var fk in model.Model.GetEntityTypes().SelectMany(e => e.GetDeclaredForeignKeys()))
            {
                fk.DeleteBehavior = fk.DeleteBehavior switch
                {
                    DeleteBehavior.Cascade => DeleteBehavior.ClientCascade,
                    DeleteBehavior.SetNull => DeleteBehavior.ClientSetNull,
                    _ => fk.DeleteBehavior
                };
            }

            // SQL Server requires FK and referenced PK columns to share
            // length and scale (PostgreSQL text columns always match).
            // Align every string FK column with its principal key column.
            foreach (var fk in model.Model.GetEntityTypes().SelectMany(e => e.GetDeclaredForeignKeys()))
            {
                var principal = fk.PrincipalKey.Properties;
                for (var i = 0; i < fk.Properties.Count && i < principal.Count; i++)
                {
                    var dependent = fk.Properties[i];
                    var principalMax = principal[i].GetMaxLength();
                    if (dependent.ClrType == typeof(string) && principalMax.HasValue &&
                        dependent.GetMaxLength() != principalMax)
                        dependent.SetMaxLength(principalMax);
                }
            }
        }
    }
}
