using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Models;

namespace KoreNet.API.Services;

/// <summary>
/// </summary>
public interface IKoreOracleIntegrationService
{
    Task<OracleEnrichmentResponse> EnrichPaymentDataAsync(OracleEnrichmentRequest request, CancellationToken ct = default);
    Task<bool> HealthCheckAsync(CancellationToken ct = default);
}
