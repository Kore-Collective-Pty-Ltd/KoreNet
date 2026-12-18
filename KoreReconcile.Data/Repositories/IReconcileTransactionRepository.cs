using KoreReconcile.Data.Entities;

namespace KoreReconcile.Data.Repositories
{
    /// <summary>
    /// Repository interface for ReconcileTransaction entities.
    /// </summary>
    public interface IReconcileTransactionRepository
    {
        Task<ReconcileTransactionEntity?> GetByIdAsync(long id, CancellationToken cancellationToken = default);
        Task<ReconcileTransactionEntity?> GetByUetrAsync(string uetr, CancellationToken cancellationToken = default);
        Task<ReconcileTransactionEntity?> GetByIdempotencyKeyAsync(string idempotencyKey, CancellationToken cancellationToken = default);
        Task<ReconcileTransactionEntity?> GetByKoreIdAsync(string koreId, CancellationToken cancellationToken = default);
        Task<ReconcileTransactionEntity?> GetByCorrelationIdAsync(Guid correlationId, CancellationToken cancellationToken = default);
        
        Task<IEnumerable<ReconcileTransactionEntity>> GetByStateAsync(string state, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileTransactionEntity>> GetByStatesAsync(IEnumerable<string> states, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileTransactionEntity>> GetPendingPollAsync(DateTime cutoffTime, int limit = 100, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileTransactionEntity>> GetByValueDateRangeAsync(DateTime startDate, DateTime endDate, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileTransactionEntity>> GetBySenderBankCodeAsync(string senderBankCode, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileTransactionEntity>> GetByBeneficiaryBankCodeAsync(string beneficiaryBankCode, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileTransactionEntity>> GetByCorridorCodeAsync(string corridorCode, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileTransactionEntity>> GetSlaBreachedAsync(CancellationToken cancellationToken = default);
        
        Task<ReconcileTransactionEntity> CreateAsync(ReconcileTransactionEntity entity, CancellationToken cancellationToken = default);
        Task<ReconcileTransactionEntity> UpdateAsync(ReconcileTransactionEntity entity, CancellationToken cancellationToken = default);
        Task<bool> UpdateStateAsync(long id, string newState, string? previousState, CancellationToken cancellationToken = default);
        Task<bool> UpdateNextPollTimeAsync(long id, DateTime nextPollAt, CancellationToken cancellationToken = default);
        Task<bool> IncrementPollCountAsync(long id, CancellationToken cancellationToken = default);
        Task<bool> SetSlaBreachedAsync(long id, string breachType, DateTime breachedAt, CancellationToken cancellationToken = default);
        
        Task<bool> ExistsAsync(long id, CancellationToken cancellationToken = default);
        Task<bool> ExistsByUetrAsync(string uetr, CancellationToken cancellationToken = default);
        Task<bool> ExistsByIdempotencyKeyAsync(string idempotencyKey, CancellationToken cancellationToken = default);
        
        Task<int> CountByStateAsync(string state, CancellationToken cancellationToken = default);
        Task<int> CountByStatesAsync(IEnumerable<string> states, CancellationToken cancellationToken = default);
        Task<int> CountPendingPollAsync(DateTime cutoffTime, CancellationToken cancellationToken = default);
        Task<int> CountSlaBreachedAsync(CancellationToken cancellationToken = default);
        
        Task<ReconcileTransactionEntity?> GetWithLegsAsync(long id, CancellationToken cancellationToken = default);
        Task<ReconcileTransactionEntity?> GetWithEvidenceAsync(long id, CancellationToken cancellationToken = default);
        Task<ReconcileTransactionEntity?> GetWithIncidentsAsync(long id, CancellationToken cancellationToken = default);
        Task<ReconcileTransactionEntity?> GetFullAsync(long id, CancellationToken cancellationToken = default);
    }

    /// <summary>
    /// Repository interface for ReconcileLeg entities.
    /// </summary>
    public interface IReconcileLegRepository
    {
        Task<ReconcileLegEntity?> GetByIdAsync(long id, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileLegEntity>> GetByTransactionIdAsync(long transactionId, CancellationToken cancellationToken = default);
        Task<ReconcileLegEntity?> GetByTransactionIdAndLegTypeAsync(long transactionId, string legType, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileLegEntity>> GetByBankCodeAsync(string bankCode, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileLegEntity>> GetByStatusAsync(string status, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileLegEntity>> GetPendingPollAsync(DateTime cutoffTime, int limit = 100, CancellationToken cancellationToken = default);
        
        Task<ReconcileLegEntity> CreateAsync(ReconcileLegEntity entity, CancellationToken cancellationToken = default);
        Task<ReconcileLegEntity> UpdateAsync(ReconcileLegEntity entity, CancellationToken cancellationToken = default);
        Task<bool> UpdateStatusAsync(long id, string newStatus, string? previousStatus, CancellationToken cancellationToken = default);
        Task<bool> SetDebitConfirmedAsync(long id, DateTime confirmedAt, string? nostroRef, CancellationToken cancellationToken = default);
        Task<bool> SetCreditConfirmedAsync(long id, DateTime confirmedAt, string? externalRef, CancellationToken cancellationToken = default);
        Task<bool> SetInboundVisibleAsync(long id, DateTime visibleAt, CancellationToken cancellationToken = default);
        Task<bool> SetUetrMismatchAsync(long id, string observedUetr, bool isTruncated, CancellationToken cancellationToken = default);
        Task<bool> SetGpiStatusAsync(long id, string gpiStatus, string? gpiUetr, DateTime lastUpdate, CancellationToken cancellationToken = default);
        
        Task<bool> ExistsAsync(long id, CancellationToken cancellationToken = default);
        Task<int> CountByTransactionIdAsync(long transactionId, CancellationToken cancellationToken = default);
    }

    /// <summary>
    /// Repository interface for ReconcileEvidence entities.
    /// </summary>
    public interface IReconcileEvidenceRepository
    {
        Task<ReconcileEvidenceEntity?> GetByIdAsync(long id, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileEvidenceEntity>> GetByTransactionIdAsync(long transactionId, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileEvidenceEntity>> GetByLegIdAsync(long legId, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileEvidenceEntity>> GetByPollRunIdAsync(long pollRunId, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileEvidenceEntity>> GetByEvidenceTypeAsync(string evidenceType, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileEvidenceEntity>> GetBySourceBankAsync(string sourceBank, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileEvidenceEntity>> GetByTransactionIdAndEvidenceTypeAsync(long transactionId, string evidenceType, CancellationToken cancellationToken = default);
        Task<ReconcileEvidenceEntity?> GetLatestByTransactionIdAsync(long transactionId, CancellationToken cancellationToken = default);
        Task<ReconcileEvidenceEntity?> GetLatestByTransactionIdAndEvidenceTypeAsync(long transactionId, string evidenceType, CancellationToken cancellationToken = default);
        
        Task<ReconcileEvidenceEntity> CreateAsync(ReconcileEvidenceEntity entity, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileEvidenceEntity>> CreateManyAsync(IEnumerable<ReconcileEvidenceEntity> entities, CancellationToken cancellationToken = default);
        
        Task<bool> ExistsAsync(long id, CancellationToken cancellationToken = default);
        Task<int> CountByTransactionIdAsync(long transactionId, CancellationToken cancellationToken = default);
        Task<int> CountByEvidenceTypeAsync(string evidenceType, CancellationToken cancellationToken = default);
    }

    /// <summary>
    /// Repository interface for ReconcilePollRun entities.
    /// </summary>
    public interface IReconcilePollRunRepository
    {
        Task<ReconcilePollRunEntity?> GetByIdAsync(long id, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcilePollRunEntity>> GetByTransactionIdAsync(long transactionId, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcilePollRunEntity>> GetByOutcomeAsync(string outcome, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcilePollRunEntity>> GetByConnectorNameAsync(string connectorName, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcilePollRunEntity>> GetPendingAsync(CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcilePollRunEntity>> GetFailedAsync(int limit = 100, CancellationToken cancellationToken = default);
        Task<ReconcilePollRunEntity?> GetLatestByTransactionIdAsync(long transactionId, CancellationToken cancellationToken = default);
        
        Task<ReconcilePollRunEntity> CreateAsync(ReconcilePollRunEntity entity, CancellationToken cancellationToken = default);
        Task<ReconcilePollRunEntity> UpdateAsync(ReconcilePollRunEntity entity, CancellationToken cancellationToken = default);
        Task<bool> CompleteAsync(long id, string outcome, string? outcomeDetail, int? durationMs, CancellationToken cancellationToken = default);
        Task<bool> FailAsync(long id, string error, string? errorCode, CancellationToken cancellationToken = default);
        Task<bool> SetStateChangedAsync(long id, string previousState, string newState, string eventTriggered, CancellationToken cancellationToken = default);
        
        Task<bool> ExistsAsync(long id, CancellationToken cancellationToken = default);
        Task<int> CountByTransactionIdAsync(long transactionId, CancellationToken cancellationToken = default);
        Task<int> CountByOutcomeAsync(string outcome, CancellationToken cancellationToken = default);
        Task<double> GetAverageDurationMsAsync(string connectorName, DateTime since, CancellationToken cancellationToken = default);
    }

    /// <summary>
    /// Repository interface for ReconcileIncident entities.
    /// </summary>
    public interface IReconcileIncidentRepository
    {
        Task<ReconcileIncidentEntity?> GetByIdAsync(long id, CancellationToken cancellationToken = default);
        Task<ReconcileIncidentEntity?> GetByIncidentIdAsync(string incidentId, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileIncidentEntity>> GetByTransactionIdAsync(long transactionId, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileIncidentEntity>> GetByStatusAsync(string status, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileIncidentEntity>> GetBySeverityAsync(string severity, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileIncidentEntity>> GetByCategoryAsync(string category, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileIncidentEntity>> GetByEscalationTargetAsync(string escalationTarget, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileIncidentEntity>> GetOpenAsync(CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileIncidentEntity>> GetOpenBySeverityAsync(string severity, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileIncidentEntity>> GetPendingEscalationAsync(CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileIncidentEntity>> GetUnacknowledgedAsync(CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileIncidentEntity>> GetWithAutomationPausedAsync(CancellationToken cancellationToken = default);
        
        Task<ReconcileIncidentEntity> CreateAsync(ReconcileIncidentEntity entity, CancellationToken cancellationToken = default);
        Task<ReconcileIncidentEntity> UpdateAsync(ReconcileIncidentEntity entity, CancellationToken cancellationToken = default);
        Task<bool> UpdateStatusAsync(long id, string newStatus, string? previousStatus, string? updatedBy, CancellationToken cancellationToken = default);
        Task<bool> AcknowledgeAsync(long id, string acknowledgedBy, string? notes, CancellationToken cancellationToken = default);
        Task<bool> SetEscalationSentAsync(long id, string channel, string? deliveryStatus, CancellationToken cancellationToken = default);
        Task<bool> SetEscalationFailedAsync(long id, string error, CancellationToken cancellationToken = default);
        Task<bool> PauseAutomationAsync(long id, CancellationToken cancellationToken = default);
        Task<bool> ResumeAutomationAsync(long id, CancellationToken cancellationToken = default);
        Task<bool> CloseAsync(long id, string? resolutionNotes, string? resolutionAction, string? closedBy, CancellationToken cancellationToken = default);
        Task<bool> UpdateInstructionPayloadAsync(long id, string instructionPayloadJson, string version, CancellationToken cancellationToken = default);
        
        Task<bool> ExistsAsync(long id, CancellationToken cancellationToken = default);
        Task<bool> ExistsByIncidentIdAsync(string incidentId, CancellationToken cancellationToken = default);
        Task<int> CountByStatusAsync(string status, CancellationToken cancellationToken = default);
        Task<int> CountBySeverityAsync(string severity, CancellationToken cancellationToken = default);
        Task<int> CountByCategoryAsync(string category, CancellationToken cancellationToken = default);
        Task<int> CountOpenAsync(CancellationToken cancellationToken = default);
        
        Task<ReconcileIncidentEntity?> GetWithHistoryAsync(long id, CancellationToken cancellationToken = default);
    }

    /// <summary>
    /// Repository interface for ReconcileIncidentHistory entities.
    /// </summary>
    public interface IReconcileIncidentHistoryRepository
    {
        Task<ReconcileIncidentHistoryEntity?> GetByIdAsync(long id, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileIncidentHistoryEntity>> GetByIncidentIdAsync(long incidentId, CancellationToken cancellationToken = default);
        Task<IEnumerable<ReconcileIncidentHistoryEntity>> GetByActionTypeAsync(string actionType, CancellationToken cancellationToken = default);
        
        Task<ReconcileIncidentHistoryEntity> CreateAsync(ReconcileIncidentHistoryEntity entity, CancellationToken cancellationToken = default);
        
        Task<int> CountByIncidentIdAsync(long incidentId, CancellationToken cancellationToken = default);
    }

    /// <summary>
    /// Repository interface for DuplicateGuard entities.
    /// </summary>
    public interface IDuplicateGuardRepository
    {
        Task<DuplicateGuardEntity?> GetByIdAsync(long id, CancellationToken cancellationToken = default);
        Task<DuplicateGuardEntity?> GetByIdempotencyKeyAsync(string idempotencyKey, CancellationToken cancellationToken = default);
        Task<DuplicateGuardEntity?> GetByUetrAsync(string uetr, CancellationToken cancellationToken = default);
        Task<IEnumerable<DuplicateGuardEntity>> GetByTransactionIdAsync(long transactionId, CancellationToken cancellationToken = default);
        Task<IEnumerable<DuplicateGuardEntity>> GetByStatusAsync(string status, CancellationToken cancellationToken = default);
        Task<IEnumerable<DuplicateGuardEntity>> GetExpiredAsync(DateTime cutoffTime, CancellationToken cancellationToken = default);
        Task<IEnumerable<DuplicateGuardEntity>> GetActiveByBeneficiaryKeyAsync(string beneficiaryKey, CancellationToken cancellationToken = default);
        
        Task<DuplicateGuardEntity> CreateAsync(DuplicateGuardEntity entity, CancellationToken cancellationToken = default);
        Task<DuplicateGuardEntity> UpdateAsync(DuplicateGuardEntity entity, CancellationToken cancellationToken = default);
        Task<bool> UpdateStatusAsync(long id, string newStatus, CancellationToken cancellationToken = default);
        Task<bool> IncrementDuplicateCountAsync(long id, string duplicateUetr, CancellationToken cancellationToken = default);
        Task<bool> AcquireLockAsync(long id, string lockHolder, CancellationToken cancellationToken = default);
        Task<bool> ReleaseLockAsync(long id, CancellationToken cancellationToken = default);
        Task<int> ExpireOldGuardsAsync(DateTime cutoffTime, CancellationToken cancellationToken = default);
        
        Task<bool> ExistsAsync(long id, CancellationToken cancellationToken = default);
        Task<bool> ExistsByIdempotencyKeyAsync(string idempotencyKey, CancellationToken cancellationToken = default);
        Task<bool> IsActiveByIdempotencyKeyAsync(string idempotencyKey, CancellationToken cancellationToken = default);
    }

    /// <summary>
    /// Repository interface for CorridorConfiguration entities.
    /// </summary>
    public interface ICorridorConfigurationRepository
    {
        Task<CorridorConfigurationEntity?> GetByIdAsync(long id, CancellationToken cancellationToken = default);
        Task<CorridorConfigurationEntity?> GetByCorridorCodeAsync(string corridorCode, CancellationToken cancellationToken = default);
        Task<CorridorConfigurationEntity?> GetDefaultAsync(CancellationToken cancellationToken = default);
        Task<IEnumerable<CorridorConfigurationEntity>> GetAllActiveAsync(CancellationToken cancellationToken = default);
        Task<IEnumerable<CorridorConfigurationEntity>> GetBySenderBankCodeAsync(string senderBankCode, CancellationToken cancellationToken = default);
        Task<IEnumerable<CorridorConfigurationEntity>> GetByBeneficiaryBankCodeAsync(string beneficiaryBankCode, CancellationToken cancellationToken = default);
        Task<IEnumerable<CorridorConfigurationEntity>> GetByCurrencyAsync(string currency, CancellationToken cancellationToken = default);
        Task<IEnumerable<CorridorConfigurationEntity>> GetByRegionAsync(string region, CancellationToken cancellationToken = default);
        Task<CorridorConfigurationEntity?> GetBestMatchAsync(string? senderBankCode, string? beneficiaryBankCode, string? currency, CancellationToken cancellationToken = default);
        
        Task<CorridorConfigurationEntity> CreateAsync(CorridorConfigurationEntity entity, CancellationToken cancellationToken = default);
        Task<CorridorConfigurationEntity> UpdateAsync(CorridorConfigurationEntity entity, CancellationToken cancellationToken = default);
        Task<bool> SetActiveAsync(long id, bool isActive, CancellationToken cancellationToken = default);
        
        Task<bool> ExistsAsync(long id, CancellationToken cancellationToken = default);
        Task<bool> ExistsByCorridorCodeAsync(string corridorCode, CancellationToken cancellationToken = default);
        Task<int> CountActiveAsync(CancellationToken cancellationToken = default);
    }
}
