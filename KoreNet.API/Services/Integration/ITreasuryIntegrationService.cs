using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Models;

namespace KoreNet.API.Services;

/// <summary>
/// </summary>
public interface ITreasuryIntegrationService
{
    Task<TreasuryReservationResponse> ReserveFundsAsync(TreasuryReservationRequest request, CancellationToken ct = default);
    Task<bool> HealthCheckAsync(CancellationToken ct = default);
}
