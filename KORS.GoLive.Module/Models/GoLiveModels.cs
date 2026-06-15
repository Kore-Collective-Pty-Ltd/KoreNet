namespace KORS.GoLive.Module.Models;

// ══════════════════════════════════════════════════════════════════
// Section 1 — System Validation
// ══════════════════════════════════════════════════════════════════

public record SystemValidationResult(
    bool AllHealthy,
    DateTime Timestamp,
    Dictionary<string, ComponentHealth> Components,
    Dictionary<string, InfrastructureHealth> Infrastructure,
    string? HaltReason = null);

public record ComponentHealth(
    string ComponentId,
    bool IsHealthy,
    string Status,
    DateTime CheckedAt,
    string? ErrorMessage = null);

public record InfrastructureHealth(
    string ResourceId,
    string ResourceType,
    bool IsHealthy,
    string Status,
    DateTime CheckedAt,
    string? ErrorMessage = null);

// ══════════════════════════════════════════════════════════════════
// Section 4 — Institutional Authority Profiles
// ══════════════════════════════════════════════════════════════════

public record InstitutionalAuthorityProfile(
    string ProfileId,
    string InstitutionId,
    string InstitutionName,
    List<AuthorizedOperator> AuthorizedOperators,
    List<TreasuryContact> TreasuryContacts,
    List<ReconciliationOfficer> ReconciliationOfficers,
    List<SettlementOfficer> SettlementOfficers,
    List<string> CorridorPermissions,
    DateTime CreatedAt,
    DateTime? LastSyncedAt,
    string? LickSignature = null);

public record AuthorizedOperator(string OperatorId, string Name, string Role, string Email, string? Phone, List<string> Permissions);
public record TreasuryContact(string ContactId, string Name, string Role, string Email, string? Phone, string Department);
public record ReconciliationOfficer(string OfficerId, string Name, string Email, string? Phone, List<string> AssignedCorridors);
public record SettlementOfficer(string OfficerId, string Name, string Email, string? Phone, List<string> AssignedRails);

// ══════════════════════════════════════════════════════════════════
// Section 5 — Global Transaction Discovery
// ══════════════════════════════════════════════════════════════════

public record GlobalTransactionDiscoveryIndex(
    string IndexId,
    DateTime GenesisTimestamp,
    DateTime CutoffTimestamp,
    long TotalTransactionsIndexed,
    Dictionary<string, long> TransactionsBySource,
    Dictionary<string, long> TransactionsByRail,
    Dictionary<string, long> TransactionsByCorridor,
    DateTime CreatedAt,
    string? LickSignature = null);

public record DiscoveredTransaction(
    string TransactionId,
    string Source,
    string Rail,
    string? Uetr,
    string? Reference,
    decimal Amount,
    string Currency,
    DateTime ValueDate,
    string? PayerBic,
    string? PayeeBic,
    string? AccountId,
    string Corridor,
    string Status,
    DateTime DiscoveredAt);

// ══════════════════════════════════════════════════════════════════
// Section 6 — Global Correlation Graph
// ══════════════════════════════════════════════════════════════════

public record GlobalTopologyGraph(
    string GraphId,
    List<TopologyNode> Nodes,
    List<TopologyEdge> Edges,
    DateTime CreatedAt,
    string? LickSignature = null);

public record TopologyNode(
    string NodeId,
    string NodeType,
    string Label,
    Dictionary<string, object>? Properties = null);

public record TopologyEdge(
    string EdgeId,
    string SourceNodeId,
    string TargetNodeId,
    string EdgeType,
    Dictionary<string, object>? Properties = null);

public static class NodeTypes
{
    public const string INSTITUTION = "INSTITUTION";
    public const string CORE_SYSTEM = "CORE_SYSTEM";
    public const string ACCOUNT = "ACCOUNT";
    public const string LEDGER = "LEDGER";
    public const string VAULT = "VAULT";
    public const string CORRIDOR = "CORRIDOR";
    public const string RAIL = "RAIL";
    public const string ARTIFACT = "ARTIFACT";
}

public static class EdgeTypes
{
    public const string POSTED_TO = "POSTED_TO";
    public const string SETTLED_VIA = "SETTLED_VIA";
    public const string MIRRORED_BY = "MIRRORED_BY";
    public const string FUNDED_BY = "FUNDED_BY";
    public const string PROVED_BY = "PROVED_BY";
}

// ══════════════════════════════════════════════════════════════════
// Section 7 — Genesis Rerun
// ══════════════════════════════════════════════════════════════════

public record GenesisCompletionReport(
    string ReportId,
    DateTime GenesisTimestamp,
    DateTime CompletionTimestamp,
    Dictionary<string, decimal> LiquidityPositions,
    Dictionary<string, decimal> CorridorBalances,
    Dictionary<string, decimal> VaultMirrorStates,
    long TotalTransactionsRecomputed,
    bool IsComplete,
    string? LickSignature = null);

// ══════════════════════════════════════════════════════════════════
// Section 8 — Canonical Ledger Merge
// ══════════════════════════════════════════════════════════════════

public record CanonicalLedgerView(
    string SnapshotId,
    string Corridor,
    LedgerLayerState RailState,
    LedgerLayerState CoreLedgerState,
    LedgerLayerState GeneralLedgerState,
    LedgerLayerState NostroState,
    LedgerLayerState VaultMirrorState,
    DriftScore DriftScore,
    DateTime CreatedAt,
    string? LickSignature = null);

public record LedgerLayerState(
    string LayerName,
    decimal Balance,
    string Currency,
    DateTime AsOfDate,
    long TransactionCount,
    string? SourceSystem = null);

public record DriftScore(
    string Corridor,
    string Grade,
    decimal Score,
    decimal MaxVariance,
    List<DriftDetail> Details,
    bool IsPassing);

public record DriftDetail(
    string Layer1,
    string Layer2,
    decimal Variance,
    decimal VariancePercent,
    string? Explanation);

public static class DriftGrades
{
    public const string PASS = "PASS";
    public const string WARN = "WARN";
    public const string FAIL = "FAIL";
    public const string CRITICAL = "CRITICAL";
}

// ══════════════════════════════════════════════════════════════════
// Section 9 — Ledger Remediation
// ══════════════════════════════════════════════════════════════════

public record LedgerRemediationResult(
    string RemediationId,
    string Corridor,
    List<RepairAction> Repairs,
    int TotalRepairs,
    int SuccessfulRepairs,
    int FailedRepairs,
    DateTime ExecutedAt,
    string? LickSignature = null);

public record RepairAction(
    string RepairId,
    string RepairClass,
    string Description,
    string TransactionId,
    string? AccountId,
    bool Success,
    string? ErrorMessage,
    DateTime ExecutedAt);

public static class RepairClasses
{
    public const string SETTLED_RAIL_NOT_POSTED = "SETTLED_RAIL_NOT_POSTED";
    public const string CORE_POSTED_GL_MISSING = "CORE_POSTED_GL_MISSING";
    public const string NOSTRO_MISMATCH = "NOSTRO_MISMATCH";
    public const string SUSPENSE_ACCUMULATION = "SUSPENSE_ACCUMULATION";
    public const string VAULT_MIRROR_DRIFT = "VAULT_MIRROR_DRIFT";
    public const string CLEARING_QUEUE_FAILURE = "CLEARING_QUEUE_FAILURE";
    public const string TRANSACTION_REPAIR = "TRANSACTION_REPAIR";
    public const string ORPHANED_POSTING = "ORPHANED_POSTING";
    public const string FX_SETTLEMENT_MISMATCH = "FX_SETTLEMENT_MISMATCH";
    public const string INFINITY_CREDIT_LINE_UNLOCK = "INFINITY_CREDIT_LINE_UNLOCK";
    public const string OMEGA_CREDIT_LINE_UNLOCK = "OMEGA_CREDIT_LINE_UNLOCK";
    public const string INFINITY_LIQUIDITY_CORRIDOR = "INFINITY_LIQUIDITY_CORRIDOR";
    public const string OMEGA_LIQUIDITY_CORRIDOR = "OMEGA_LIQUIDITY_CORRIDOR";
    public const string INFINITY_PRESETTLEMENT = "INFINITY_PRESETTLEMENT";
    public const string OMEGA_PRESETTLEMENT = "OMEGA_PRESETTLEMENT";
}

// ══════════════════════════════════════════════════════════════════
// Section 10 — Global Payment Recovery
// ══════════════════════════════════════════════════════════════════

public record PaymentRecoveryResult(
    string RecoveryId,
    int TotalUnresolved,
    int RecoveredCount,
    int PendingCount,
    int FailedCount,
    List<RecoveryAction> Actions,
    DateTime ExecutedAt,
    string? LickSignature = null,
    List<ForcePostRecoveryDetail>? ForcePostDetails = null);

/// <summary>
/// Detail record for each force-post execution during recovery sweep.
/// Links the global sweep transaction to the ForceLocalPostingService execution.
/// </summary>
public record ForcePostRecoveryDetail(
    string TransactionId,
    string CertificateId,
    string ExecutionId,
    bool Success,
    string FinalState,
    string PostingInstructionId,
    bool SlaBreached,
    List<string> DispatchedChannels,
    string? ErrorCode = null,
    string? ErrorMessage = null);

public record RecoveryAction(
    string ActionId,
    string TransactionId,
    string ActionType,
    bool Success,
    string? ErrorMessage,
    string? ArtifactRequestId,
    DateTime ExecutedAt);

// ══════════════════════════════════════════════════════════════════
// Section 11 — Bank Artifact Automation
// ══════════════════════════════════════════════════════════════════

public record ArtifactRequest(
    string RequestId,
    string TransactionId,
    string ArtifactType,
    string InstitutionId,
    string RoutedToProfileId,
    string Status,
    DateTime RequestedAt,
    DateTime? SlaDeadline,
    DateTime? FulfilledAt,
    string? ErrorMessage = null);

public static class ArtifactRequestStatuses
{
    public const string PENDING = "PENDING";
    public const string SENT = "SENT";
    public const string ACKNOWLEDGED = "ACKNOWLEDGED";
    public const string FULFILLED = "FULFILLED";
    public const string SLA_BREACHED = "SLA_BREACHED";
    public const string FAILED = "FAILED";
}

// ══════════════════════════════════════════════════════════════════
// Section 12 — Parity Validation
// ══════════════════════════════════════════════════════════════════

public record ParityValidationResult(
    string ValidationId,
    string Corridor,
    bool AllConverged,
    Dictionary<string, decimal> LayerBalances,
    decimal MaxVariance,
    List<ParityCheck> Checks,
    DateTime ValidatedAt,
    string? LickSignature = null);

public record ParityCheck(
    string CheckId,
    string Layer1,
    string Layer2,
    decimal Balance1,
    decimal Balance2,
    decimal Variance,
    bool Converged,
    string? Explanation);

// ══════════════════════════════════════════════════════════════════
// Section 13 — Corridor Activation
// ══════════════════════════════════════════════════════════════════

public record CorridorActivationResult(
    string Corridor,
    bool ExecutionEnabled,
    string DriftGrade,
    bool ParityValidated,
    bool SentinelApproved,
    DateTime ActivatedAt,
    string? LickSignature = null,
    string? BlockReason = null);

// ══════════════════════════════════════════════════════════════════
// Section 14 — Permanent Monitoring
// ══════════════════════════════════════════════════════════════════

public record MonitoringLoopState(
    string LoopId,
    string MonitorType,
    bool IsActive,
    DateTime LastExecutionAt,
    DateTime NextExecutionAt,
    int ConsecutiveCleanRuns,
    int TotalIncidentsDetected,
    string? LastIncidentId = null);

public static class MonitorTypes
{
    public const string SETTLEMENT_ACTIVITY = "SETTLEMENT_ACTIVITY";
    public const string POSTING_PARITY = "POSTING_PARITY";
    public const string NOSTRO_DRIFT = "NOSTRO_DRIFT";
    public const string SUSPENSE_GROWTH = "SUSPENSE_GROWTH";
    public const string VAULT_SYNCHRONIZATION = "VAULT_SYNCHRONIZATION";
}

// ══════════════════════════════════════════════════════════════════
// Section 15 — Autonomous Control Handover
// ══════════════════════════════════════════════════════════════════

public record ControlHandoverResult(
    bool Success,
    string HandoverId,
    string TransferredTo,
    List<string> GovernanceRulesActivated,
    List<string> RiskMonitorsActivated,
    List<string> ComplianceValidatorsActivated,
    DateTime HandoverAt,
    string? LickSignature = null);

// ══════════════════════════════════════════════════════════════════
// Section 16 — Global Go-Live Report
// ══════════════════════════════════════════════════════════════════

public record GoLiveReport(
    string ReportId,
    DateTime GeneratedAt,
    string GlobalAutonomyState,
    List<string> ConnectorsDeployed,
    List<string> CorridorsActivated,
    int TransactionsRecovered,
    int LedgerRepairsExecuted,
    int ForceLocalPostingSucceeded,
    List<string> OutstandingIncidents,
    SystemValidationResult SystemValidation,
    GenesisCompletionReport GenesisReport,
    List<CanonicalLedgerView> LedgerSnapshots,
    List<CorridorActivationResult> CorridorActivations,
    List<MonitoringLoopState> MonitoringLoops,
    ControlHandoverResult ControlHandover,
    string SentinelState = "UNKNOWN",
    string GbccState = "UNKNOWN",
    string KorsState = "UNKNOWN",
    string? LickSignature = null,
    string? AuditAnchorHash = null,
    GoLiveCrossValidationResult? CrossValidation = null,
    GlobalBankDeploymentResult? BankDeployment = null,
    GlobalEntityMergeResult? EntityMerge = null,
    OrchestrationRunResult? Orchestration = null);

public static class GlobalAutonomyStates
{
    public const string INITIALIZING = "INITIALIZING";
    public const string VALIDATING = "VALIDATING";
    public const string DISCOVERING = "DISCOVERING";
    public const string CORRELATING = "CORRELATING";
    public const string REMEDIATING = "REMEDIATING";
    public const string RECOVERING = "RECOVERING";
    public const string VALIDATING_PARITY = "VALIDATING_PARITY";
    public const string ACTIVATING = "ACTIVATING";
    public const string MONITORING = "MONITORING";
    public const string ACTIVE = "ACTIVE";
    public const string HALTED = "HALTED";
}
