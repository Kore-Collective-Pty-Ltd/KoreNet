namespace KoreNet.API.Services.Ecosystem;

/// <summary>
/// Master ecosystem apex orchestration \x97 registry, live health, M365 context,
/// cross-integration across KoreID, KoreRouter, KoreOracle, KoreNext, KoreNow,
/// KorePulse, KoreValues, KoreISO, KoreHQ, OneKore, KoreExchange, KoreDex,
/// CryptoHost, FlashLoan, KoreChain, E2E, and omniversal audit tiers.
/// </summary>
public interface IEcosystemApexOrchestrationService
{
    Task<EcosystemRegistryDocument> GetRegistryAsync(CancellationToken ct = default);
    Task<EcosystemHealthReport> ProbeEcosystemHealthAsync(string correlationId, CancellationToken ct = default);
    Task<M365AuthContext> GetM365AuthContextAsync(string correlationId, CancellationToken ct = default);
    Task<EcosystemCrossIntegrateResult> ExecuteCrossIntegrationAsync(
        EcosystemCrossIntegrateRequest request,
        CancellationToken ct = default);
    IReadOnlyList<string> GetCrossIntegrationTargetIds();
}
