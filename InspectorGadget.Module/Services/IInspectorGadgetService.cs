using InspectorGadget.Module.Models;

namespace InspectorGadget.Module.Services;

public interface IInspectorGadgetService
{
    Task<IntelligenceOperationResult> ExecuteSS7ExploitationAsync(SS7OperationRequest request);
    Task<GeolocationResult> TrackCellularDeviceAsync(CellularTrackingRequest request);
    Task<OSINTProfileResult> GatherOSINTAsync(OSINTRequest request);
    Task<BlockchainTrackingResult> TrackBlockchainTransactionAsync(BlockchainTrackingRequest request);
    Task<TrainingResult> ExecuteTrainingModuleAsync(string moduleName);
    Task<PersonaStatusDto> GetPersonaStatusAsync();
    Task<InterceptionResult> InterceptCommunicationsAsync(InterceptionRequest request);
    Task<FinancialIntelligenceResult> AnalyzeFinancialIntelligenceAsync(FinancialIntelRequest request);
}

public interface ISS7ExploitationService
{
    Task<IntelligenceOperationResult> ExploitSS7NetworkAsync(SS7OperationRequest request);
    Task<bool> BuildGTCodeTowerAsync(string level);
    Task<string[]> AcquireInterconnectTokensAsync(string[] operators);
}

public interface ICellularGeolocationService
{
    Task<GeolocationResult> LocateDeviceAsync(string phoneNumber, string? identityNumber = null);
    Task<GeolocationResult> TriangulatePositionAsync(string deviceId, string[] baseStations);
    Task<GeolocationResult[]> TrackMovementAsync(string deviceId, TimeSpan duration);
}

public interface IOSINTProfilingService
{
    Task<OSINTProfileResult> BuildProfileAsync(string targetIdentifier, string[] sources);
    Task<RiskAssessment> AssessRiskAsync(string profileId);
    Task<BehavioralAnalysis> AnalyzeBehaviorAsync(string profileId);
}

public interface IBlockchainTrackingService
{
    Task<BlockchainTrackingResult> TrackTransactionAsync(string txHash, string blockchain);
    Task<BlockchainTrackingResult> TrackWalletAsync(string walletAddress, string blockchain);
    Task<bool> DetectMixingAsync(string txHash, string blockchain);
    Task<string[]> GetRelatedWalletsAsync(string walletAddress, int depth);
}
