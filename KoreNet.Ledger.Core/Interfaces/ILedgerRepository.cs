using KoreNet.Ledger.Core.Domain;
using KoreNet.Ledger.Core.Enums;

namespace KoreNet.Ledger.Core.Interfaces;

/// <summary>
/// Repository interface for ledger operations.
/// </summary>
public interface ILedgerRepository
{
    Task<LedgerEntry?> GetEntryAsync(Guid entryId);
    Task<LedgerEntry?> GetEntryByKoreIdAsync(string koreId);
    Task<List<LedgerEntry>> GetEntriesByCorrelationIdAsync(string correlationId);
    Task<List<LedgerEntry>> GetEntriesByStateAsync(PromotionState state, int limit = 100);
    Task<List<LedgerEntry>> GetEntriesByLayerAsync(LedgerLayer layer, int limit = 100);
    Task<LedgerEntry> CreateEntryAsync(LedgerEntry entry);
    Task<LedgerEntry> UpdateEntryAsync(LedgerEntry entry);
    Task AddPromotionHistoryAsync(PromotionHistoryEntry historyEntry);
    Task<List<PromotionHistoryEntry>> GetPromotionHistoryAsync(Guid entryId);
    Task<SigningMandate?> GetApplicableMandateAsync(LedgerEntry entry);
    Task<long> GetNextSequenceNumberAsync(LedgerLayer layer);
}

/// <summary>
/// Repository interface for liquidity facility operations.
/// </summary>
public interface ILiquidityFacilityRepository
{
    Task<LiquidityFacility?> GetFacilityAsync(Guid facilityId);
    Task<LiquidityFacility?> GetFacilityByCodeAsync(string facilityCode);
    Task<List<LiquidityFacility>> GetActiveFacilitiesAsync();
    Task<List<LiquidityFacility>> GetFacilitiesByTypeAsync(LiquidityFacilityType type);
    Task<LiquidityFacility> CreateFacilityAsync(LiquidityFacility facility);
    Task<LiquidityFacility> UpdateFacilityAsync(LiquidityFacility facility);
    Task AddDepositAsync(RecognizedLiquidityDeposit deposit);
    Task AddDrawdownAsync(FacilityDrawdown drawdown);
    Task UpdateExposureAsync(CounterpartyExposure exposure);
    Task<List<CounterpartyExposure>> GetExposuresAsync(Guid facilityId);
    Task<decimal> GetTotalExposureForCounterpartyAsync(string counterpartyId);
}

/// <summary>
/// Repository interface for institutional identity operations.
/// </summary>
public interface IInstitutionalIdentityRepository
{
    Task<InstitutionalIdentity?> GetIdentityAsync(Guid identityId);
    Task<InstitutionalIdentity?> GetIdentityByCodeAsync(string institutionCode);
    Task<List<InstitutionalIdentity>> GetActiveIdentitiesAsync();
    Task<InstitutionalIdentity> CreateIdentityAsync(InstitutionalIdentity identity);
    Task<InstitutionalIdentity> UpdateIdentityAsync(InstitutionalIdentity identity);
    Task<AuthorizedSignatory?> GetSignatoryAsync(Guid signatoryId);
    Task<List<AuthorizedSignatory>> GetSignatoriesForInstitutionAsync(Guid institutionId);
    Task<AuthorizedSignatory> AddSignatoryAsync(AuthorizedSignatory signatory);
    Task<AuthorizedSignatory> UpdateSignatoryAsync(AuthorizedSignatory signatory);
    Task<SigningMandate?> GetMandateAsync(Guid mandateId);
    Task<List<SigningMandate>> GetMandatesForInstitutionAsync(Guid institutionId);
    Task<SigningMandate> AddMandateAsync(SigningMandate mandate);
    Task<SigningSession> CreateSigningSessionAsync(SigningSession session);
    Task<SigningSession?> GetSigningSessionAsync(Guid sessionId);
    Task<SigningSession> UpdateSigningSessionAsync(SigningSession session);
    Task AddSignatureRecordAsync(SignatureRecord record);
}

/// <summary>
/// Repository interface for audit hash chain operations.
/// </summary>
public interface IAuditHashChainRepository
{
    Task<AuditHashChain?> GetChainAsync(Guid chainId);
    Task<AuditHashChain?> GetChainByIdAsync(string chainId);
    Task<AuditHashChain?> GetActiveChainForLayerAsync(LedgerLayer layer);
    Task<AuditHashChain> CreateChainAsync(AuditHashChain chain);
    Task<AuditHashChain> UpdateChainAsync(AuditHashChain chain);
    Task<AuditBlock> AddBlockAsync(AuditBlock block);
    Task<AuditBlock?> GetBlockAsync(Guid blockId);
    Task<AuditBlock?> GetBlockByNumberAsync(Guid chainId, long blockNumber);
    Task<List<AuditBlock>> GetBlocksAsync(Guid chainId, long fromBlock, long toBlock);
    Task AddEntryAsync(AuditEntry entry);
    Task<List<AuditEntry>> GetEntriesForBlockAsync(Guid blockId);
    Task<List<AuditEntry>> QueryEntriesAsync(LegalReplayRequest request);
    Task AddCheckpointAsync(ChainCheckpoint checkpoint);
    Task<List<ChainCheckpoint>> GetCheckpointsAsync(Guid chainId);
    Task<SovereignRepositoryEntry> PublishToRepositoryAsync(SovereignRepositoryEntry entry);
    Task<List<SovereignRepositoryEntry>> GetRepositoryEntriesAsync(string repositoryId);
}

/// <summary>
/// Repository interface for Sentinel alert operations.
/// </summary>
public interface ISentinelAlertRepository
{
    Task<SentinelAlert?> GetAlertAsync(Guid alertId);
    Task<SentinelAlert?> GetAlertByReferenceAsync(string alertReference);
    Task<List<SentinelAlert>> GetActiveAlertsAsync();
    Task<List<SentinelAlert>> GetAlertsByTypeAsync(SentinelAlertType alertType);
    Task<List<SentinelAlert>> GetAlertsBySeverityAsync(AlertSeverity severity);
    Task<List<SentinelAlert>> GetUnacknowledgedAlertsAsync();
    Task<SentinelAlert> CreateAlertAsync(SentinelAlert alert);
    Task<SentinelAlert> UpdateAlertAsync(SentinelAlert alert);
    Task AddEvidenceAsync(AlertEvidence evidence);
    Task<List<AlertEvidence>> GetEvidenceForAlertAsync(Guid alertId);
    Task AddSoarActionAsync(SoarAction action);
    Task<SoarAction> UpdateSoarActionAsync(SoarAction action);
    Task<List<SoarAction>> GetActionsForAlertAsync(Guid alertId);
    Task<SentinelDetectionRule?> GetDetectionRuleAsync(string ruleId);
    Task<List<SentinelDetectionRule>> GetActiveDetectionRulesAsync();
    Task<SentinelDetectionRule> CreateDetectionRuleAsync(SentinelDetectionRule rule);
    Task<SentinelDetectionRule> UpdateDetectionRuleAsync(SentinelDetectionRule rule);
}
