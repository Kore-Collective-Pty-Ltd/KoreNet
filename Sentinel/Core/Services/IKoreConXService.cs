using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public interface IKoreConXService
{
    Task<DefenseLayerStatus> GetDefenseLayerStatusAsync();
    Task<TruthLayerValidationResult> ValidateTruthLayerAsync(string transactionId);
    Task<DefraudSniffResult> ExecuteDefraudSniffAnalysisAsync(KrptTrigger trigger);
    Task<GlobalNodeSyncResult> SyncWithGlobalNodesAsync();
    Task<KoreSafeOverrideResult> ExecuteEmergencyOverrideAsync(EmergencyOverrideRequest request);
    Task<UCC1UCC3ValidationResult> ValidateUCCFilingAsync(KoreConXUCCFilingRequest request);
    Task<QuantumProofValidationResult> ValidateQuantumProofAsync(string ledgerEntryId);
    Task<bool> InitializeDefenseLayersAsync();
    Task<List<ActiveDefenseTrigger>> GetActiveDefenseTriggersAsync();
    Task<KoreConXComplianceValidationResult> ValidateComplianceFrameworksAsync(string transactionId);
}
