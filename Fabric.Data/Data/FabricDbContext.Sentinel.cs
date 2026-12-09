using Microsoft.EntityFrameworkCore;
using SentinelModuleEntities = Sentinel.Module.Entities;
using SentinelLedgerEntities = Sentinel.LedgerFinality.Entities;
using SentinelEscalationEntities = Sentinel.Escalation.Module.Data.Entities;
using SentinelInboundEntities = Sentinel.Inbound.Module.Data.Entities;
using SentinelWorkerModels = KoreNet.Sentinel.Worker.Models;
using SentinelCoreModels = Sentinel.Core.Models;
using SentinelCoreServices = Sentinel.Core.Services;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── Sentinel module family (migrated from PostgreSQL private schemas into
        //    the shared Fabric store — schema "sentinel") ────────────────────
        // DbSet names are domain-prefixed because several sub-domains converged
        // on the same names (Transactions, StateTransitions, PatternTrackers,
        // SentinelOperators) and other module families share this context.

        // ── Sentinel.Core (was Sentinel.Core.Data.SentinelDbContext) ─────────
        public DbSet<SentinelCoreModels.Bond> SentinelCoreBonds { get; set; }
        public DbSet<SentinelCoreModels.VaultAccount> SentinelCoreVaultAccounts { get; set; }
        public DbSet<SentinelCoreModels.MultisigApproval> SentinelCoreMultisigApprovals { get; set; }
        public DbSet<SentinelCoreModels.VaultPairing> SentinelCoreVaultPairings { get; set; }
        public DbSet<SentinelCoreModels.FamilyDirectorEntity> SentinelCoreFamilyDirectorEntities { get; set; }
        public DbSet<SentinelCoreModels.ApiKey> SentinelCoreApiKeys { get; set; }
        public DbSet<SentinelCoreModels.UserIdentity> SentinelCoreUserIdentities { get; set; }
        public DbSet<SentinelCoreModels.AccessPermission> SentinelCoreAccessPermissions { get; set; }
        public DbSet<SentinelCoreModels.KCSASasginIntegration> SentinelCoreKcsaSasginIntegrations { get; set; }
        public DbSet<SentinelCoreServices.AlertDefinition> SentinelCoreAlertDefinitions { get; set; }
        public DbSet<SentinelCoreServices.TriggerDefinition> SentinelCoreTriggerDefinitions { get; set; }
        public DbSet<SentinelCoreServices.AlertExecution> SentinelCoreAlertExecutions { get; set; }
        public DbSet<SentinelCoreServices.TriggerExecution> SentinelCoreTriggerExecutions { get; set; }
        public DbSet<SentinelCoreServices.WatchlistEntity> SentinelCoreWatchlistEntities { get; set; }
        public DbSet<SentinelCoreModels.SuspiciousActivity> SentinelCoreSuspiciousActivities { get; set; }
        public DbSet<SentinelCoreServices.RemediationExecution> SentinelCoreRemediationExecutions { get; set; }
        public DbSet<SentinelCoreModels.EmergencyPaymentRequest> SentinelCoreEmergencyPaymentRequests { get; set; }
        public DbSet<SentinelCoreModels.ProductionTraceRecord> SentinelCoreProductionTraceRecords { get; set; }
        public DbSet<SentinelCoreModels.SentinelOperator> SentinelCoreOperators { get; set; }
        public DbSet<SentinelCoreModels.AuditSentinelOperator> AuditSentinelCoreOperators { get; set; }

        // ── Sentinel.Module (was Sentinel.Module.Data.SentinelDbContext) ─────
        public DbSet<SentinelModuleEntities.SentinelTransaction> SentinelTransactions { get; set; }
        public DbSet<SentinelModuleEntities.TransactionStateTransition> SentinelStateTransitions { get; set; }
        public DbSet<SentinelModuleEntities.ExternalObservation> SentinelExternalObservations { get; set; }
        public DbSet<SentinelModuleEntities.SentinelEvent> SentinelEvents { get; set; }
        public DbSet<SentinelModuleEntities.ExpectedEvidence> SentinelExpectedEvidences { get; set; }
        public DbSet<SentinelModuleEntities.EscalationTask> SentinelEscalationTasks { get; set; }
        public DbSet<SentinelModuleEntities.IncidentPack> SentinelIncidentPacks { get; set; }
        public DbSet<SentinelModuleEntities.DivergenceRecord> SentinelDivergenceRecords { get; set; }
        public DbSet<SentinelModuleEntities.PatternTracker> SentinelPatternTrackers { get; set; }

        // ── Sentinel.LedgerFinality (was Sentinel.LedgerFinality.Data.LedgerFinalityDbContext)
        public DbSet<SentinelLedgerEntities.LedgerFinalityTransaction> LedgerFinalityTransactions { get; set; }
        public DbSet<SentinelLedgerEntities.LedgerStateTransition> LedgerFinalityStateTransitions { get; set; }
        public DbSet<SentinelLedgerEntities.PostingAttestation> LedgerFinalityPostingAttestations { get; set; }
        public DbSet<SentinelLedgerEntities.HardSlaClockEntry> LedgerFinalityHardSlaClockEntries { get; set; }
        public DbSet<SentinelLedgerEntities.RegulatorBundle> LedgerFinalityRegulatorBundles { get; set; }
        public DbSet<SentinelLedgerEntities.NarrativeLock> LedgerFinalityNarrativeLocks { get; set; }
        public DbSet<SentinelLedgerEntities.ReplaySettlementRecord> LedgerFinalityReplaySettlementRecords { get; set; }
        public DbSet<SentinelLedgerEntities.SpendabilityTest> LedgerFinalitySpendabilityTests { get; set; }
        public DbSet<SentinelLedgerEntities.PatternTracker> LedgerFinalityPatternTrackers { get; set; }
        public DbSet<SentinelLedgerEntities.PatternExposureReport> LedgerFinalityPatternExposureReports { get; set; }
        public DbSet<SentinelLedgerEntities.LedgerViolationEvent> LedgerFinalityViolationEvents { get; set; }
        public DbSet<SentinelLedgerEntities.SentinelAutoActionLog> LedgerFinalityAutoActionLogs { get; set; }

        // ── Sentinel.Escalation.Module (was Sentinel.Escalation.Module.Data.SentinelDbContext)
        public DbSet<SentinelEscalationEntities.SentinelCaseEntity> SentinelCases { get; set; }
        public DbSet<SentinelEscalationEntities.SentinelEscalationEventEntity> SentinelEscalationEvents { get; set; }
        public DbSet<SentinelEscalationEntities.SentinelTimerEntity> SentinelTimers { get; set; }

        // ── Sentinel.Inbound.Module (was Sentinel.Inbound.Module.Data.SentinelInboundDbContext)
        public DbSet<SentinelInboundEntities.SentinelInboundIncidentEntity> SentinelInboundIncidents { get; set; }
        public DbSet<SentinelInboundEntities.SentinelInboundTransitionEntity> SentinelInboundTransitions { get; set; }
        public DbSet<SentinelInboundEntities.SentinelInboundEvidenceEntity> SentinelInboundEvidence { get; set; }
        public DbSet<SentinelInboundEntities.SentinelInboundNarrativeEntity> SentinelInboundNarratives { get; set; }
        public DbSet<SentinelInboundEntities.SentinelNarrativeChangeEntity> SentinelNarrativeChanges { get; set; }
        public DbSet<SentinelInboundEntities.SentinelInboundEscalationEntity> SentinelInboundEscalations { get; set; }
        public DbSet<SentinelInboundEntities.SentinelBankLedgerInferenceEntity> SentinelBankLedgerInferences { get; set; }
        public DbSet<SentinelInboundEntities.SentinelRegulatorBriefingEntity> SentinelRegulatorBriefings { get; set; }
        public DbSet<SentinelInboundEntities.SentinelSubmissionEntity> SentinelSubmissions { get; set; }
        public DbSet<SentinelInboundEntities.SentinelInboundSignalEntity> SentinelInboundSignals { get; set; }
        public DbSet<SentinelInboundEntities.SentinelShadowModeStateEntity> SentinelShadowModeStates { get; set; }
        public DbSet<SentinelInboundEntities.SentinelShadowModeDetectionEntity> SentinelShadowModeDetections { get; set; }
        public DbSet<SentinelInboundEntities.SentinelLiveFireStateEntity> SentinelLiveFireStates { get; set; }
        public DbSet<SentinelInboundEntities.SentinelLiveFireActionEntity> SentinelLiveFireActions { get; set; }

        // ── KoreNet.Sentinel.Worker (was KoreNet.Sentinel.Worker.Data.SentinelDbContext)
        public DbSet<SentinelWorkerModels.PaymentVisibilityState> SentinelPaymentVisibilityStates { get; set; }
        public DbSet<SentinelWorkerModels.EscalationEventLog> SentinelEscalationEventLogs { get; set; }
    }
}
