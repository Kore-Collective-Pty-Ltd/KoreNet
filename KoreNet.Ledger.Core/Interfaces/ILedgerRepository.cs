using KoreNet.Ledger.Core.Domain;
using KoreNet.Ledger.Core.Enums;

namespace KoreNet.Ledger.Core.Interfaces;

public record PagedResult<T>(List<T> Items, int TotalCount, int Page, int PageSize);

public record LedgerEntryFilter
{
    public LedgerLayer? Layer { get; init; }
    public PromotionState? State { get; init; }
    public LegalStatus? LegalStatus { get; init; }
    public RecognitionState? RecognitionState { get; init; }
    public string? Currency { get; init; }
    public decimal? MinAmount { get; init; }
    public decimal? MaxAmount { get; init; }
    public DateTime? FromDate { get; init; }
    public DateTime? ToDate { get; init; }
    public string? SourceVaultId { get; init; }
    public string? DestinationVaultId { get; init; }
}

/// <summary>
/// Repository interface for ledger operations with full CRUD, pagination, and transaction support.
/// </summary>
public interface ILedgerRepository
{
    Task<LedgerEntry?> GetEntryAsync(Guid entryId, CancellationToken cancellationToken = default);
    Task<LedgerEntry?> GetEntryByKoreIdAsync(string koreId, CancellationToken cancellationToken = default);
    Task<List<LedgerEntry>> GetEntriesByCorrelationIdAsync(string correlationId, CancellationToken cancellationToken = default);
    Task<List<LedgerEntry>> GetEntriesByStateAsync(PromotionState state, int limit = 100, CancellationToken cancellationToken = default);
    Task<List<LedgerEntry>> GetEntriesByLayerAsync(LedgerLayer layer, int limit = 100, CancellationToken cancellationToken = default);
    Task<PagedResult<LedgerEntry>> GetEntriesPagedAsync(LedgerEntryFilter filter, int page = 1, int pageSize = 50, CancellationToken cancellationToken = default);
    Task<List<LedgerEntry>> GetEntriesByDateRangeAsync(DateTime from, DateTime to, LedgerLayer? layer = null, CancellationToken cancellationToken = default);
    Task<List<LedgerEntry>> GetPendingPromotionEntriesAsync(int limit = 100, CancellationToken cancellationToken = default);
    Task<List<LedgerEntry>> GetStuckEntriesAsync(TimeSpan threshold, CancellationToken cancellationToken = default);
    Task<LedgerEntry> CreateEntryAsync(LedgerEntry entry, CancellationToken cancellationToken = default);
    Task<LedgerEntry> UpdateEntryAsync(LedgerEntry entry, CancellationToken cancellationToken = default);
    Task<List<LedgerEntry>> BulkCreateEntriesAsync(List<LedgerEntry> entries, CancellationToken cancellationToken = default);
    Task BulkUpdateStateAsync(List<Guid> entryIds, PromotionState newState, string reason, CancellationToken cancellationToken = default);
    Task SoftDeleteEntryAsync(Guid entryId, string deletedBy, string reason, CancellationToken cancellationToken = default);
    Task AddPromotionHistoryAsync(PromotionHistoryEntry historyEntry, CancellationToken cancellationToken = default);
    Task<List<PromotionHistoryEntry>> GetPromotionHistoryAsync(Guid entryId, CancellationToken cancellationToken = default);
    Task<SigningMandate?> GetApplicableMandateAsync(LedgerEntry entry, CancellationToken cancellationToken = default);
    Task<long> GetNextSequenceNumberAsync(LedgerLayer layer, CancellationToken cancellationToken = default);
    Task<Dictionary<PromotionState, int>> GetStateCountsAsync(LedgerLayer? layer = null, CancellationToken cancellationToken = default);
    Task<decimal> GetTotalAmountByStateAsync(PromotionState state, string currency, CancellationToken cancellationToken = default);
    Task<bool> ExistsAsync(string koreId, CancellationToken cancellationToken = default);
}

public record FacilityFilter
{
    public LiquidityFacilityType? Type { get; init; }
    public string? Currency { get; init; }
    public bool? IsActive { get; init; }
    public bool? IsFrozen { get; init; }
    public decimal? MinAvailableLimit { get; init; }
}

/// <summary>
/// Repository interface for liquidity facility operations with full lifecycle management.
/// </summary>
public interface ILiquidityFacilityRepository
{
    Task<LiquidityFacility?> GetFacilityAsync(Guid facilityId, CancellationToken cancellationToken = default);
    Task<LiquidityFacility?> GetFacilityByCodeAsync(string facilityCode, CancellationToken cancellationToken = default);
    Task<List<LiquidityFacility>> GetActiveFacilitiesAsync(CancellationToken cancellationToken = default);
    Task<List<LiquidityFacility>> GetFacilitiesByTypeAsync(LiquidityFacilityType type, CancellationToken cancellationToken = default);
    Task<PagedResult<LiquidityFacility>> GetFacilitiesPagedAsync(FacilityFilter filter, int page = 1, int pageSize = 50, CancellationToken cancellationToken = default);
    Task<List<LiquidityFacility>> GetFacilitiesByCurrencyAsync(string currency, CancellationToken cancellationToken = default);
    Task<List<LiquidityFacility>> GetFacilitiesNearLimitAsync(decimal utilizationThreshold = 0.9m, CancellationToken cancellationToken = default);
    Task<LiquidityFacility> CreateFacilityAsync(LiquidityFacility facility, CancellationToken cancellationToken = default);
    Task<LiquidityFacility> UpdateFacilityAsync(LiquidityFacility facility, CancellationToken cancellationToken = default);
    Task FreezeFacilityAsync(Guid facilityId, string reason, string frozenBy, CancellationToken cancellationToken = default);
    Task UnfreezeFacilityAsync(Guid facilityId, string reason, string unfrozenBy, CancellationToken cancellationToken = default);
    Task AddDepositAsync(RecognizedLiquidityDeposit deposit, CancellationToken cancellationToken = default);
    Task<RecognizedLiquidityDeposit?> GetDepositAsync(Guid depositId, CancellationToken cancellationToken = default);
    Task<RecognizedLiquidityDeposit?> GetDepositByReferenceAsync(string depositReference, CancellationToken cancellationToken = default);
    Task<List<RecognizedLiquidityDeposit>> GetDepositsForFacilityAsync(Guid facilityId, CancellationToken cancellationToken = default);
    Task<RecognizedLiquidityDeposit> UpdateDepositAsync(RecognizedLiquidityDeposit deposit, CancellationToken cancellationToken = default);
    Task AddDrawdownAsync(FacilityDrawdown drawdown, CancellationToken cancellationToken = default);
    Task<FacilityDrawdown?> GetDrawdownAsync(Guid drawdownId, CancellationToken cancellationToken = default);
    Task<FacilityDrawdown?> GetDrawdownByReferenceAsync(string drawdownReference, CancellationToken cancellationToken = default);
    Task<List<FacilityDrawdown>> GetDrawdownsForFacilityAsync(Guid facilityId, DrawdownStatus? status = null, CancellationToken cancellationToken = default);
    Task<FacilityDrawdown> UpdateDrawdownAsync(FacilityDrawdown drawdown, CancellationToken cancellationToken = default);
    Task<List<FacilityDrawdown>> GetOverdueDrawdownsAsync(CancellationToken cancellationToken = default);
    Task UpdateExposureAsync(CounterpartyExposure exposure, CancellationToken cancellationToken = default);
    Task<List<CounterpartyExposure>> GetExposuresAsync(Guid facilityId, CancellationToken cancellationToken = default);
    Task<decimal> GetTotalExposureForCounterpartyAsync(string counterpartyId, CancellationToken cancellationToken = default);
    Task<List<CounterpartyExposure>> GetExposuresExceedingLimitAsync(CancellationToken cancellationToken = default);
    Task<Dictionary<string, decimal>> GetExposureSummaryByCounterpartyAsync(CancellationToken cancellationToken = default);
    Task RecalculateFacilityUtilizationAsync(Guid facilityId, CancellationToken cancellationToken = default);
}

public record IdentityFilter
{
    public bool? IsActive { get; init; }
    public bool? IsSuspended { get; init; }
    public string? Country { get; init; }
    public string? BicCode { get; init; }
}

/// <summary>
/// Repository interface for institutional identity operations with dual control and mandate management.
/// </summary>
public interface IInstitutionalIdentityRepository
{
    Task<InstitutionalIdentity?> GetIdentityAsync(Guid identityId, CancellationToken cancellationToken = default);
    Task<InstitutionalIdentity?> GetIdentityByCodeAsync(string institutionCode, CancellationToken cancellationToken = default);
    Task<InstitutionalIdentity?> GetIdentityByLeiAsync(string lei, CancellationToken cancellationToken = default);
    Task<InstitutionalIdentity?> GetIdentityByBicAsync(string bicCode, CancellationToken cancellationToken = default);
    Task<List<InstitutionalIdentity>> GetActiveIdentitiesAsync(CancellationToken cancellationToken = default);
    Task<PagedResult<InstitutionalIdentity>> GetIdentitiesPagedAsync(IdentityFilter filter, int page = 1, int pageSize = 50, CancellationToken cancellationToken = default);
    Task<InstitutionalIdentity> CreateIdentityAsync(InstitutionalIdentity identity, CancellationToken cancellationToken = default);
    Task<InstitutionalIdentity> UpdateIdentityAsync(InstitutionalIdentity identity, CancellationToken cancellationToken = default);
    Task SuspendIdentityAsync(Guid identityId, string reason, string suspendedBy, CancellationToken cancellationToken = default);
    Task ReactivateIdentityAsync(Guid identityId, string reason, string reactivatedBy, CancellationToken cancellationToken = default);
    Task<AuthorizedSignatory?> GetSignatoryAsync(Guid signatoryId, CancellationToken cancellationToken = default);
    Task<AuthorizedSignatory?> GetSignatoryByUserIdAsync(Guid institutionId, string userId, CancellationToken cancellationToken = default);
    Task<List<AuthorizedSignatory>> GetSignatoriesForInstitutionAsync(Guid institutionId, CancellationToken cancellationToken = default);
    Task<List<AuthorizedSignatory>> GetActiveSignatoriesForInstitutionAsync(Guid institutionId, CancellationToken cancellationToken = default);
    Task<List<AuthorizedSignatory>> GetSignatoriesByRoleAsync(Guid institutionId, InstitutionalRole role, CancellationToken cancellationToken = default);
    Task<AuthorizedSignatory> AddSignatoryAsync(AuthorizedSignatory signatory, CancellationToken cancellationToken = default);
    Task<AuthorizedSignatory> UpdateSignatoryAsync(AuthorizedSignatory signatory, CancellationToken cancellationToken = default);
    Task SuspendSignatoryAsync(Guid signatoryId, string reason, string suspendedBy, CancellationToken cancellationToken = default);
    Task<SigningMandate?> GetMandateAsync(Guid mandateId, CancellationToken cancellationToken = default);
    Task<SigningMandate?> GetMandateByCodeAsync(string mandateCode, CancellationToken cancellationToken = default);
    Task<List<SigningMandate>> GetMandatesForInstitutionAsync(Guid institutionId, CancellationToken cancellationToken = default);
    Task<List<SigningMandate>> GetActiveMandatesForInstitutionAsync(Guid institutionId, CancellationToken cancellationToken = default);
    Task<SigningMandate?> GetApplicableMandateForAmountAsync(Guid institutionId, decimal amount, CancellationToken cancellationToken = default);
    Task<SigningMandate> AddMandateAsync(SigningMandate mandate, CancellationToken cancellationToken = default);
    Task<SigningMandate> UpdateMandateAsync(SigningMandate mandate, CancellationToken cancellationToken = default);
    Task DeactivateMandateAsync(Guid mandateId, string reason, string deactivatedBy, CancellationToken cancellationToken = default);
    Task<SigningSession> CreateSigningSessionAsync(SigningSession session, CancellationToken cancellationToken = default);
    Task<SigningSession?> GetSigningSessionAsync(Guid sessionId, CancellationToken cancellationToken = default);
    Task<SigningSession?> GetSigningSessionByReferenceAsync(string sessionReference, CancellationToken cancellationToken = default);
    Task<List<SigningSession>> GetPendingSigningSessionsAsync(Guid institutionId, CancellationToken cancellationToken = default);
    Task<List<SigningSession>> GetExpiredSigningSessionsAsync(CancellationToken cancellationToken = default);
    Task<SigningSession> UpdateSigningSessionAsync(SigningSession session, CancellationToken cancellationToken = default);
    Task AddSignatureRecordAsync(SignatureRecord record, CancellationToken cancellationToken = default);
    Task<List<SignatureRecord>> GetSignaturesForSessionAsync(Guid sessionId, CancellationToken cancellationToken = default);
    Task<bool> ValidateDualControlAsync(Guid sessionId, CancellationToken cancellationToken = default);
    Task<RoleAssignment> AddRoleAssignmentAsync(RoleAssignment assignment, CancellationToken cancellationToken = default);
    Task<List<RoleAssignment>> GetRoleAssignmentsForUserAsync(Guid institutionId, string userId, CancellationToken cancellationToken = default);
    Task RevokeRoleAssignmentAsync(Guid assignmentId, string reason, string revokedBy, CancellationToken cancellationToken = default);
}

public record AuditEntryFilter
{
    public Guid? ChainId { get; init; }
    public Guid? BlockId { get; init; }
    public Guid? EntityId { get; init; }
    public string? KoreId { get; init; }
    public string? ActorId { get; init; }
    public AuditEventType? EventType { get; init; }
    public DateTime? FromTimestamp { get; init; }
    public DateTime? ToTimestamp { get; init; }
}

/// <summary>
/// Repository interface for audit hash chain operations with legal replay and sovereign repository support.
/// </summary>
public interface IAuditHashChainRepository
{
    Task<AuditHashChain?> GetChainAsync(Guid chainId, CancellationToken cancellationToken = default);
    Task<AuditHashChain?> GetChainByIdAsync(string chainId, CancellationToken cancellationToken = default);
    Task<AuditHashChain?> GetActiveChainForLayerAsync(LedgerLayer layer, CancellationToken cancellationToken = default);
    Task<List<AuditHashChain>> GetAllChainsAsync(CancellationToken cancellationToken = default);
    Task<List<AuditHashChain>> GetChainsByLayerAsync(LedgerLayer layer, CancellationToken cancellationToken = default);
    Task<AuditHashChain> CreateChainAsync(AuditHashChain chain, CancellationToken cancellationToken = default);
    Task<AuditHashChain> UpdateChainAsync(AuditHashChain chain, CancellationToken cancellationToken = default);
    Task SealChainAsync(Guid chainId, string sealedBy, string reason, CancellationToken cancellationToken = default);
    Task<AuditBlock> AddBlockAsync(AuditBlock block, CancellationToken cancellationToken = default);
    Task<AuditBlock?> GetBlockAsync(Guid blockId, CancellationToken cancellationToken = default);
    Task<AuditBlock?> GetBlockByNumberAsync(Guid chainId, long blockNumber, CancellationToken cancellationToken = default);
    Task<AuditBlock?> GetBlockByHashAsync(string blockHash, CancellationToken cancellationToken = default);
    Task<AuditBlock?> GetLatestBlockAsync(Guid chainId, CancellationToken cancellationToken = default);
    Task<List<AuditBlock>> GetBlocksAsync(Guid chainId, long fromBlock, long toBlock, CancellationToken cancellationToken = default);
    Task<long> GetBlockCountAsync(Guid chainId, CancellationToken cancellationToken = default);
    Task AddEntryAsync(AuditEntry entry, CancellationToken cancellationToken = default);
    Task AddEntriesBatchAsync(List<AuditEntry> entries, CancellationToken cancellationToken = default);
    Task<AuditEntry?> GetEntryAsync(Guid entryId, CancellationToken cancellationToken = default);
    Task<AuditEntry?> GetEntryByHashAsync(string entryHash, CancellationToken cancellationToken = default);
    Task<List<AuditEntry>> GetEntriesForBlockAsync(Guid blockId, CancellationToken cancellationToken = default);
    Task<List<AuditEntry>> GetEntriesForEntityAsync(Guid entityId, CancellationToken cancellationToken = default);
    Task<List<AuditEntry>> GetEntriesForKoreIdAsync(string koreId, CancellationToken cancellationToken = default);
    Task<PagedResult<AuditEntry>> GetEntriesPagedAsync(AuditEntryFilter filter, int page = 1, int pageSize = 100, CancellationToken cancellationToken = default);
    Task<List<AuditEntry>> QueryEntriesAsync(LegalReplayRequest request, CancellationToken cancellationToken = default);
    Task AddCheckpointAsync(ChainCheckpoint checkpoint, CancellationToken cancellationToken = default);
    Task<ChainCheckpoint?> GetCheckpointAsync(Guid checkpointId, CancellationToken cancellationToken = default);
    Task<ChainCheckpoint?> GetLatestCheckpointAsync(Guid chainId, CancellationToken cancellationToken = default);
    Task<List<ChainCheckpoint>> GetCheckpointsAsync(Guid chainId, CancellationToken cancellationToken = default);
    Task<bool> VerifyChainIntegrityAsync(Guid chainId, CancellationToken cancellationToken = default);
    Task<SovereignRepositoryEntry> PublishToRepositoryAsync(SovereignRepositoryEntry entry, CancellationToken cancellationToken = default);
    Task<SovereignRepositoryEntry?> GetRepositoryEntryAsync(Guid entryId, CancellationToken cancellationToken = default);
    Task<SovereignRepositoryEntry?> GetRepositoryEntryByReferenceAsync(string entryReference, CancellationToken cancellationToken = default);
    Task<List<SovereignRepositoryEntry>> GetRepositoryEntriesAsync(string repositoryId, CancellationToken cancellationToken = default);
    Task<List<SovereignRepositoryEntry>> GetRepositoryEntriesForChainAsync(Guid chainId, CancellationToken cancellationToken = default);
}

public record AlertFilter
{
    public SentinelAlertType? AlertType { get; init; }
    public AlertSeverity? Severity { get; init; }
    public AlertStatus? Status { get; init; }
    public string? AssignedTo { get; init; }
    public DateTime? FromDate { get; init; }
    public DateTime? ToDate { get; init; }
    public string? KoreId { get; init; }
}

/// <summary>
/// Repository interface for Sentinel alert operations with 6-tier escalation and SOAR integration.
/// </summary>
public interface ISentinelAlertRepository
{
    Task<SentinelAlert?> GetAlertAsync(Guid alertId, CancellationToken cancellationToken = default);
    Task<SentinelAlert?> GetAlertByReferenceAsync(string alertReference, CancellationToken cancellationToken = default);
    Task<List<SentinelAlert>> GetActiveAlertsAsync(CancellationToken cancellationToken = default);
    Task<List<SentinelAlert>> GetAlertsByTypeAsync(SentinelAlertType alertType, CancellationToken cancellationToken = default);
    Task<List<SentinelAlert>> GetAlertsBySeverityAsync(AlertSeverity severity, CancellationToken cancellationToken = default);
    Task<List<SentinelAlert>> GetUnacknowledgedAlertsAsync(CancellationToken cancellationToken = default);
    Task<PagedResult<SentinelAlert>> GetAlertsPagedAsync(AlertFilter filter, int page = 1, int pageSize = 50, CancellationToken cancellationToken = default);
    Task<List<SentinelAlert>> GetAlertsForKoreIdAsync(string koreId, CancellationToken cancellationToken = default);
    Task<List<SentinelAlert>> GetAlertsRequiringEscalationAsync(CancellationToken cancellationToken = default);
    Task<List<SentinelAlert>> GetAlertsAssignedToAsync(string assignee, CancellationToken cancellationToken = default);
    Task<SentinelAlert> CreateAlertAsync(SentinelAlert alert, CancellationToken cancellationToken = default);
    Task<SentinelAlert> UpdateAlertAsync(SentinelAlert alert, CancellationToken cancellationToken = default);
    Task AcknowledgeAlertAsync(Guid alertId, string acknowledgedBy, CancellationToken cancellationToken = default);
    Task AssignAlertAsync(Guid alertId, string assignedTo, string assignedBy, CancellationToken cancellationToken = default);
    Task EscalateAlertAsync(Guid alertId, int newTier, string escalatedBy, string reason, CancellationToken cancellationToken = default);
    Task ResolveAlertAsync(Guid alertId, string resolvedBy, string resolution, CancellationToken cancellationToken = default);
    Task CloseAlertAsync(Guid alertId, string closedBy, string reason, CancellationToken cancellationToken = default);
    Task MarkAsFalsePositiveAsync(Guid alertId, string markedBy, string reason, CancellationToken cancellationToken = default);
    Task AddEvidenceAsync(AlertEvidence evidence, CancellationToken cancellationToken = default);
    Task<AlertEvidence?> GetEvidenceAsync(Guid evidenceId, CancellationToken cancellationToken = default);
    Task<List<AlertEvidence>> GetEvidenceForAlertAsync(Guid alertId, CancellationToken cancellationToken = default);
    Task AddSoarActionAsync(SoarAction action, CancellationToken cancellationToken = default);
    Task<SoarAction?> GetSoarActionAsync(Guid actionId, CancellationToken cancellationToken = default);
    Task<SoarAction> UpdateSoarActionAsync(SoarAction action, CancellationToken cancellationToken = default);
    Task<List<SoarAction>> GetActionsForAlertAsync(Guid alertId, CancellationToken cancellationToken = default);
    Task<List<SoarAction>> GetPendingSoarActionsAsync(CancellationToken cancellationToken = default);
    Task<List<SoarAction>> GetFailedSoarActionsAsync(CancellationToken cancellationToken = default);
    Task<SentinelDetectionRule?> GetDetectionRuleAsync(string ruleId, CancellationToken cancellationToken = default);
    Task<SentinelDetectionRule?> GetDetectionRuleByIdAsync(Guid id, CancellationToken cancellationToken = default);
    Task<List<SentinelDetectionRule>> GetActiveDetectionRulesAsync(CancellationToken cancellationToken = default);
    Task<List<SentinelDetectionRule>> GetAllDetectionRulesAsync(CancellationToken cancellationToken = default);
    Task<SentinelDetectionRule> CreateDetectionRuleAsync(SentinelDetectionRule rule, CancellationToken cancellationToken = default);
    Task<SentinelDetectionRule> UpdateDetectionRuleAsync(SentinelDetectionRule rule, CancellationToken cancellationToken = default);
    Task EnableDetectionRuleAsync(string ruleId, string enabledBy, CancellationToken cancellationToken = default);
    Task DisableDetectionRuleAsync(string ruleId, string disabledBy, string reason, CancellationToken cancellationToken = default);
    Task<Dictionary<SentinelAlertType, int>> GetAlertCountsByTypeAsync(CancellationToken cancellationToken = default);
    Task<Dictionary<AlertSeverity, int>> GetAlertCountsBySeverityAsync(CancellationToken cancellationToken = default);
    Task<int> GetOpenAlertCountAsync(CancellationToken cancellationToken = default);
}
