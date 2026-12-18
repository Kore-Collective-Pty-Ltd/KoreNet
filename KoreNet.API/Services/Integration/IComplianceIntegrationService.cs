using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Models;

namespace KoreNet.API.Services;

/// <summary>
/// </summary>
public interface IComplianceIntegrationService
{
    Task<bool> ValidateAMLAsync(AMLValidationRequest request, CancellationToken ct = default);
    Task<bool> ValidateSanctionsAsync(SanctionsValidationRequest request, CancellationToken ct = default);
    Task<bool> HealthCheckAsync(CancellationToken ct = default);
}
