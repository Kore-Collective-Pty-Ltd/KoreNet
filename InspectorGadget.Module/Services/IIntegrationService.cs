using InspectorGadget.Module.Models;

namespace InspectorGadget.Module.Services;

public interface IIntegrationService
{
    Task<SentinelStatusResult> GetSentinelStatusAsync(SentinelStatusRequest request);
    Task<KoreMeshStatusResult> GetKoreMeshStatusAsync(KoreMeshStatusRequest request);
    Task<QuantumSatelliteMeshResult> GetQuantumSatelliteMeshStatusAsync(QuantumSatelliteMeshRequest request);
    Task<MASSStatusResult> GetMASSStatusAsync(MASSStatusRequest request);
    Task<BenhiiStatusResult> GetBenhiiStatusAsync(BenhiiStatusRequest request);
    Task<AdmiralTogoResult> ExecuteAdmiralTogoAsync(AdmiralTogoRequest request);
    Task<CaptainBentonResult> ExecuteCaptainBentonAsync(CaptainBentonRequest request);
    Task<KingKongResult> ExecuteKingKongAsync(KingKongRequest request);
    Task<GeneralBenjiiResult> ExecuteGeneralBenjiiAsync(GeneralBenjiiRequest request);
    Task<BenjiiIntegrationStatusResponse> GetBenjiiIntegrationStatusAsync(string correlationId);
    Task<HachikoResult> ExecuteHachikoAsync(HachikoRequest request);
}
